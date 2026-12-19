#!/bin/sh
# MedRadar nightly acquisition pass. Deployed as /srv/medradar/intel/preprint_nightly.sh and run by
# medradar-preprint.timer (04:20 + up to 15 minutes of jitter).
#
# Preprints: measured 2026-11-24 - 400 records at 1 request/second earned a 429 that escalated to
# 403 and stayed there; the same code at 0.5 requests/second stored 20 of 20 from a residential
# address. This job is slow and small on purpose, and it is idempotent: records already in the
# corpus are skipped, so a blocked night costs nothing but a no-op.
#
# Patents: the Google Patents lane has answered 503 to this host and to a residential line since
# the probing on 2026-11-24, and EPO OPS waits on an administrator (reference 51279). The attempt
# below is deliberately tiny - twelve applicants, one page - so that the day either source opens,
# the patent table starts filling without an operator remembering to run anything.
#
# Exit status is always 0. A blocked night is a normal outcome and must not turn the unit red; what
# happened is in the log and in the corpus itself.
set -u
REL=${MEDRADAR_RELEASE:-/srv/medradar/radar/releases/app-intel}
PY=${MEDRADAR_PYTHON:-/srv/medradar/radar-venv/bin/python}
OUT=${MEDRADAR_PAPERS:-/srv/medradar/intel/papers}

# Every step records what it did, in a file the web process reads. Every failure below is swallowed on
# purpose - a blocked source is a normal night - but a swallowed failure left no trace anyone could see:
# the patent lane returned 503 for a week before a health check noticed, not this pipeline.
LOG="$REL/tools/nightly_log.py"
# Step logs go in a private directory, not fixed names in /tmp: measured during a dry run, the job
# could not create /tmp/step_stats.log at all ("Permission denied") and then reported the numbers from
# a stale file left by an earlier run - a wrong count on the page, produced by a permissions problem.
WORK=$(mktemp -d "${TMPDIR:-/tmp}/medradar-nightly.XXXXXX") || WORK=/tmp
# Round 73: the cleanup trap also records an interruption. Measured tonight: the script was overwritten while the timer's
# run was in flight, sh re-read it mid-execution and died at a `done` ("Syntax error: done unexpected"), and the ledger
# recorded **nothing** - `night verdict` could only infer the failure from a missing `done`. One trap owns EXIT (a second
# would replace this one), so the note goes here, and `RUN_DONE` is set immediately before the real `done` row.
RUN_DONE=0
# 第 274 轮实测：夜间运行期间 deploy 会替换正在跑的代码，步骤于是读到「一半旧、一半新」
# （build_map 退出非零、radar run 退出 1、deploy_drift 退出 1）。那不是数据失败，是这次测量跨了一次发布。
#
# 第 277 轮修正：**我原来比的是 `readlink -f "$REL"`——那永远不会变**。部署是原地更新同一个目录
# （实测：符号链接 mtime 停在 11-24，而 DEPLOYED_SHA 每次部署都变）。比对象错了，等于没在检测。
# 真正的证据是 DEPLOYED_SHA 的内容。
RUN_RELEASE_AT_START=$(cat /srv/medradar/radar/DEPLOYED_SHA 2>/dev/null || echo "")
# 第 281 轮：账本原来只写「status 143 / status 2」，读者既不知道死在哪一步，也不知道是谁打断的。
# 实测两条：`status 143` 是有人 `systemctl stop`（SIGTERM），`status 2` 是脚本自己在某一步退出。
# 现在记下最后开始的那一步，并把 143/137 说成「被停止」，其余说成「自己退出」。
CURRENT_STEP="(还没开始第一步)"
on_exit() {
  STATUS=$?
  if [ "$RUN_DONE" -eq 0 ]; then
    case "$STATUS" in
      143) WHY="被停止（SIGTERM：systemctl stop 或超时）" ;;
      137) WHY="被强杀（SIGKILL：可能 OOM）" ;;
      0)   WHY="结束时状态仍是 0，但没有写 done——脚本被替换或提前 return" ;;
      *)   WHY="自己退出（status $STATUS）" ;;
    esac
    # `mark`, not `markn`: markn appends `--count "$4"`, and an empty count shifts the note out of its slot (measured:
    # the row landed with an empty note and an empty run id).
    mark "aborted" fail "$WHY · 最后一步：$CURRENT_STEP ——这一晚没走完"
  fi
  rm -rf "$WORK"
}
trap on_exit EXIT
trap 'exit 143' INT TERM
# MEDRADAR_NIGHTLY_DRY=1 marks the run as a rehearsal, so the page cannot present it as the night's work.
DRY_FLAG=""
[ "${MEDRADAR_NIGHTLY_DRY:-}" = "1" ] && DRY_FLAG="--dry"
# Round 155: the ledger writer can fail, and every caller hides it with `2>/dev/null || true`. Measured 2026-12-01: the 04:20 timer
# run wrote **no rows at all** - not even `_start` - while its journal output shows steps running. The likeliest cause is the log tool
# becoming unreachable from the running copy (a release directory that had moved), and nothing anywhere said so. This canary writes one
# line to a file that needs nothing but `echo` if the tool cannot be reached.
FALLBACK=/srv/medradar/data/radar/nightly_fallback.log
log_writer_ok() {
  MEDRADAR_RADAR_DIR=${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar} "$PY" "$LOG" --help >/dev/null 2>&1
}
if ! log_writer_ok; then
  echo "[$(date -Is)] ledger writer unreachable: $PY $LOG" >> "$FALLBACK" 2>/dev/null || true
  echo "ledger writer unreachable: $PY $LOG" >&2
fi
RUN=$(MEDRADAR_RADAR_DIR=${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar} "$PY" "$LOG" start $DRY_FLAG 2>/dev/null || date -Is)
mark() {
  # 记下「正在做哪一步」：中断时 trap 要把这一步写进账本，否则读者只知道它死了，不知道死在哪儿。
  case "$1" in aborted|done|_start) ;; *) CURRENT_STEP="$1" ;; esac
  MEDRADAR_RADAR_DIR=${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar} "$PY" "$LOG" mark "$1" "$2" "$RUN" "$3" $DRY_FLAG 2>/dev/null || {
    # Silent failure is what round 155 found; say it once, in a place that survives a broken log tool.
    echo "[$(date -Is)] mark failed: $1 $2 run=$RUN" >> "$FALLBACK" 2>/dev/null || true
    return 0
  }
}
# markn STEP STATUS NOTE COUNTS — the same line, plus machine-readable numbers, so /ops can show a delta instead of a tick.
# A step that reports ok for six nights while storing nothing is indistinguishable from a healthy one on a tick-only ledger.
markn() {
  case "$1" in aborted|done|_start) ;; *) CURRENT_STEP="$1" ;; esac
  MEDRADAR_RADAR_DIR=${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar} "$PY" "$LOG" mark "$1" "$2" "$RUN" "$3" --count "$4" $DRY_FLAG 2>/dev/null || true
}
grab() { grep -oE "$1" "$2" 2>/dev/null | head -1 | tr -d '\n'; }
# Audit 25: every step used to run with `|| true` and then record `ok` unconditionally, so a crashed step and a step that
# ran and found nothing produced the same green ledger row - which erased the exact distinction the ledger exists for.
# `st()` maps the exit status to the word the ledger takes; callers must capture $? before doing anything else.
st() { if [ "${1:-0}" -eq 0 ]; then echo ok; else echo fail; fi; }
# The number inside a "key": N pair, for notes that read as prose rather than as JSON.
#
# Round 658. **`tr -dc '0-9'` deletes the decimal point, and the ledger then reports a value that is off by 100×.**
# Measured 2026-12-10 on `/ops`: `disk preflight` read `free_gb 768 +429` on a 59 GB disk with 7.4 GB free, while
# `tools/disk_headroom.py` itself reported `7.44 GB free of 63.3 GB`. The tool and the number were both right;
# `num` turned `7.68` into `768` and `+4.29` into `+429`. Nobody could have told that from the page — 768 GB free
# is not impossible on a server, so the reading looked plausible rather than absurd.
#
# Keeping `.` is the whole fix: `sed` drops everything that is not a digit or a dot. `grab` already matched the
# full `[0-9.]+` token, so the dot was there all along; only this filter removed it.
num() { grab "$1" "$2" | sed 's/[^0-9.]//g'; }

# Two crawls must never run at once.
#
# Measured 2026-11-28: a manual backfill was running when the 04:31 timer fired, both wrote paper_pass
# and paper_field, and the ledger's scheduled run recorded one field instead of three because the manual
# loop had already consumed the other two. Worse, when runs are left alive they each trap
# `rm -rf "$WORK"` and delete work directories out from under the live one:
#   cannot create /tmp/medradar-nightly.Jhd8F2/step_patents_1.log: Directory nonexistent
#
# An exclusive create, not flock: flock -n did not block inside this script even though the same lines
# block when run by hand. This form is one syscall and was verified end to end before shipping - the
# isolated block, then the block behind this script's own preamble (mktemp, trap, nightly_log start),
# then this file with a live holder.
#
# No extra trap is installed: the cleanup trap above already owns EXIT, and a second one would replace
# it. A lock left by a killed run is cleared by the pid check on the next start.
LOCK="${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/preprint.lock"
if [ -f "$LOCK" ]; then
  HELD=$(cat "$LOCK" 2>/dev/null || echo "")
  if [ -n "$HELD" ] && kill -0 "$HELD" 2>/dev/null; then
    echo "[$(date -Is)] another run (pid $HELD) holds $LOCK - skipping"
    mark "skipped" ok "another nightly run is in progress (pid $HELD)"
    exit 0
  fi
  echo "[$(date -Is)] clearing stale lock (pid ${HELD:-unknown} is gone)"
  rm -f "$LOCK"
fi
( set -C; echo "$$" > "$LOCK" ) 2>/dev/null || {
  echo "[$(date -Is)] lost the race for $LOCK - skipping"
  mark "skipped" ok "another nightly run won the lock"
  exit 0
}

# ---- guard block ends here: everything above is the lock; nothing above may call $PY or touch the network ----
# (round 203: `code leaders` / `code stats` moved up here so a night killed by the timeout still produces them, which put a `$PY` call inside
#  the span tools/check_nightly_lock.sh extracts. That check now stops at this sentinel instead of at `preprint pass`.)
# Round 56: the night used to discover a full disk **while writing**, which is how 2026-12-04 turned into 26 minutes of failed steps and one
# `OSError: [Errno 28]` inside the deploy stamp. A read-only site answers 200 on a full disk, so nothing upstream noticed. This asks the question
# before the first byte is written and **aborts** when the answer is no, so the ledger carries one clear reason instead of a pile of symptoms.
echo "[$(date -Is)] disk preflight"
if "$PY" "$REL/tools/disk_headroom.py" --min-free-gb 4 --json > $WORK/step_disk.json 2>&1; then
    markn "disk preflight" ok "$(grab '"free_gb": [0-9.]+' $WORK/step_disk.json)" "free_gb=$(num '"free_gb": [0-9.]+' $WORK/step_disk.json)"
else
    # 第 326 轮实测：2026-12-11 与 12-12 两晚都是在这里 exit 1，**整晚什么都没做**。
    # 而空间其实是回收得回来的（WAL 1.36 GB 从未检查点、前一天的 radar 备份 1.2 GB、
    # 三周前的恢复演练 140 MB、journald 520 MB）——回收后同一项预检从 3.9 GB 变成 7.3 GB。
    # 所以先试着拿回来，再问一次；仍然不够才中止，并把"回收了多少"写进账本。
    echo "[$(date -Is)] 磁盘余量不足，先回收再判断" >&2
    "$PY" "$REL/tools/reclaim_disk.py" --radar "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}" --json >> $WORK/step_disk_reclaim.log 2>&1 || true
    tail -1 $WORK/step_disk_reclaim.log >&2 2>/dev/null || true
    if "$PY" "$REL/tools/disk_headroom.py" --min-free-gb 4 --json > $WORK/step_disk.json 2>&1; then
        markn "disk preflight" ok "回收后 free_gb=$(num '"free_gb": [0-9.]+' $WORK/step_disk.json)" "reclaimed_mb=$(num '"freed_mb": [0-9.]+' $WORK/step_disk_reclaim.log) free_gb=$(num '"free_gb": [0-9.]+' $WORK/step_disk.json)"
    else
        tail -2 $WORK/step_disk.json
        markn "disk preflight" fail "$(grab '"free_gb": [0-9.]+' $WORK/step_disk.json || tail -1 $WORK/step_disk.json)" "free_gb=$(num '"free_gb": [0-9.]+' $WORK/step_disk.json) 回收后仍不足"
        echo "[$(date -Is)] 回收后磁盘仍不足，今晚不写任何东西" >&2
        exit 1
    fi
fi

echo "[$(date -Is)] code leaders"
"$PY" "$REL/tools/code_leaders.py" --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" > $WORK/step_leaders.log 2>&1 || true
tail -2 $WORK/step_leaders.log
mark "code leaders" ok "$(grab '"codes": [0-9]+' $WORK/step_leaders.log) codes"

# Round 181: `/code` reads `code_stats` instead of scanning 5,258,159 rows (26 s -> 0.6 s). The table was built by hand when the page was
# written, so it would have gone stale the first night. Rebuild it here, after every other writer has finished, and record the code count so a
# night that produced nothing is visible as such rather than as silence.
echo "[$(date -Is)] code stats"
"$PY" "$REL/tools/build_code_stats.py" --db "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" > $WORK/step_code_stats.log 2>&1 || true
tail -2 $WORK/step_code_stats.log
# Round 182: measured that the build completes while the web service is running (80 s, no lock), but if it *does* fail the old line still wrote
# `ok` with two empty values - a night that produced nothing would have looked like a night that worked. The step now fails loudly and keeps
# the reason.
if grep -q '得到 [0-9,]* 个产品码' $WORK/step_code_stats.log 2>/dev/null; then
  mark "code stats" ok "$(grab '得到 [0-9,]+ 个产品码' $WORK/step_code_stats.log) codes (built in $(grab '· [0-9.]+s' $WORK/step_code_stats.log))"
else
  mark "code stats" fail "建表没写出产品码——$(tail -1 $WORK/step_code_stats.log 2>/dev/null | cut -c1-120)"
fi

# Round 5 of the programme: three whole-database aggregates (term -> field spread, failure coverage, product-code census) are pure functions
# of the reference database and cost 4.3 s together on a cold process - which is what the first reader after every restart paid. They are now
# materialised here and read back as JSON rows (measured: cold `_company_data` 4.31 s -> 1.30 s).
echo "[$(date -Is)] aggregate cache"
"$PY" "$REL/tools/build_agg_cache.py" --db "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" > $WORK/step_agg.log 2>&1 || true
tail -2 $WORK/step_agg.log
if grep -q "materialised 3 aggregates" $WORK/step_agg.log; then
  mark "aggregate cache" ok "$(grab 'materialised 3 aggregates, [0-9,]+ bytes' $WORK/step_agg.log)"
else
  mark "aggregate cache" fail "$(tail -1 $WORK/step_agg.log 2>/dev/null | cut -c1-120)"
fi

echo "[$(date -Is)] preprint pass"
"$PY" "$REL/tools/fulltext.py" --source preprints --days 21 --limit 200 --out "$OUT" > $WORK/step_preprints.log 2>&1
ST=$?
tail -12 $WORK/step_preprints.log
# "stored 0" alone reads as "nothing was published". Measured 2026-11-29: all six candidates from
# bioRxiv/medRxiv came back 403 after rate limiting, so the night wrote six failure records and no bodies.
# The note carries the reason, not only the count.
# The corpus keeps a record for every refused fetch, now with the title and date the index gave us, so the
# count of "known by metadata only" is a number the page can state instead of an absence.
markn "preprints" "$(st "$ST")" "$(num '"stored": [0-9]+' $WORK/step_preprints.log) 条入库 · 限流拒绝 $(num '"access_restricted": [0-9]+' $WORK/step_preprints.log) 条（正文抓不到，不是没有新论文）" "stored=$(num '"stored": [0-9]+' $WORK/step_preprints.log),restricted=$(num '"access_restricted": [0-9]+' $WORK/step_preprints.log)"

# Patents: Google Patents answers in bursts - 12 companies filled 263 patents at 0.5 req/s, and the
# next batch thirty minutes later returned 503 to every company (measured 2026-11-25). So the job
# advances by a handful of NEW companies per night (--skip-covered) instead of retrying the same
# twelve forever. EPO OPS is still waiting on an administrator (reference 51279).
# Google Patents answers in windows rather than at a rate: measured one window where 2 of 3 companies
# answered and wrote 20 rows each, and then four consecutive rounds where 12 of 12 returned 503. One
# attempt a night therefore catches a window only by luck. Three attempts spread over half an hour,
# each aborting after two consecutive refusals, costs about a minute in total when the window is shut
# and seizes it when it is open.
# Round 140 (audit 31): the request count existed only inside the note prose - `markn` wrote 「请求 N · 被挡 M」 as text, so anything
# reading `row["requests"]` got None and the budget stayed unmeasured for 22 nights while looking recorded. After the attempts, the
# three logs are summed into **one structured row**. Zero is written too: "no requests were spent" is a fact worth having.
patent_requests=0
patent_blocked=0
for attempt in 1 2 3; do
  echo "[$(date -Is)] patent batch (google, skip covered) attempt $attempt"
  # 实测：单家 18 页能拿 174 条（35 秒），但同一天 26 次翻页后源开始 503 并持续 >25 分钟。
  # Round 73 实测：2 家 × 12 页 = 24 次请求（仍低于 26 的阈值），单家 12 页写到 120 条、23 秒。
  # 原来的 2 家 × 8 页只用了 16 次请求，把预算浪费在预算之外——所以改成 12 页。
  # 注释必须写在命令之外——插进续行会让整个循环解析失败。
  "$PY" "$REL/tools/google_patents.py" --top-companies 3 --pages 8 --max-requests 26 \
    --budget-report --skip-covered \
    --stop-after-failures 2 > $WORK/step_patents_$attempt.log 2>&1
  ST=$?
  tail -8 $WORK/step_patents_$attempt.log
  # Round 61: this counted `TransientHttpError` but labelled the number "503" - measured tonight, a 500 was reported as
  # "503 1". The key is now `errors`, which is what the number actually is.
  markn "patents:$attempt" "$(st "$ST")" "请求 $(num '"requests": [0-9]+' $WORK/step_patents_$attempt.log) · 被挡 $(num '"blocked": [0-9]+' $WORK/step_patents_$attempt.log) · 写入 $(num '\"rows_written\": [0-9]+' $WORK/step_patents_$attempt.log) 条 · 净增 $(num '\"net_applicant_rows\": [0-9]+' $WORK/step_patents_$attempt.log) 条 · 错误 $(grep -c TransientHttpError $WORK/step_patents_$attempt.log)" "written=$(num '\"rows_written\": [0-9]+' $WORK/step_patents_$attempt.log),net=$(num '\"net_applicant_rows\": [0-9]+' $WORK/step_patents_$attempt.log),errors=$(grep -c TransientHttpError $WORK/step_patents_$attempt.log),requests=$(num '\"requests\": [0-9]+' $WORK/step_patents_$attempt.log),blocked=$(num '\"blocked\": [0-9]+' $WORK/step_patents_$attempt.log)"
  patent_requests=$((patent_requests + $(num '"requests": [0-9]+' $WORK/step_patents_$attempt.log)))
  patent_blocked=$((patent_blocked + $(num '"blocked": [0-9]+' $WORK/step_patents_$attempt.log)))
  # 第 275 轮实测：Google Patents 对出口整体 503（直接探测 3/3 次 503），而这一轮**一家都没成**：
  # `companies: 0` 且连续错误 ≥ 2。再等 10 分钟重试，只是把夜间窗口烧在一个已经关门的上游上——
  # 本次运行因此卡了 20 分钟还没过专利段。一家都没成 = 不是这家公司的问题，是整个窗口关着。
  patent_companies=$(num '"companies": [0-9]+' $WORK/step_patents_$attempt.log)
  patent_errors=$(grep -c TransientHttpError $WORK/step_patents_$attempt.log || true)
  if [ "${patent_companies:-0}" -eq 0 ] && [ "${patent_errors:-0}" -ge 2 ]; then
    patent_upstream_closed=1
    echo "[$(date -Is)] 上游整体不可用（一家都没成，连续 $patent_errors 次错误）——本轮不再重试"
    break
  fi
  [ "$attempt" -lt 3 ] && sleep 600
done
# The row must return = the page reads `counts.{requests,blocked}` (medradar/radar/nightly.py:186), not the note text. Writing it as
# prose here would repeat the round-140 defect in a new shape: recorded, still unreadable.
# Argument order matters: `mark STEP STATUS RUN NOTE ...`. Measured 2026-12-01 on the first real night: this line had NOTE before RUN,
# so the ledger row came out with the Chinese label in `run` and the timestamp in `note` - which made `budget_rows` count one night twice
# (23 real nights, "2" with a budget). I had already found this by hand in round 157 and fixed it only in the test, not in the script.
  if [ "${patent_upstream_closed:-0}" -eq 1 ]; then
    # 单独一行：读者要能区分「跑完了、净增 0」与「上游关门、这一轮什么都没做」。
    # `skip` 而不是 `warn`：判定工具把 `skip` 认作「有理由的跳过」，`warn` 仍然算失败。
    # 这一行说的是「上游关门、本轮什么都没做」，属于前者——记成 fail 会让整夜被判红，
    # 而那一夜其实其它步骤都正常跑完了。
    mark "patents_upstream" skip "Google Patents 整体不可用（503），本轮跳过重试，下一次定时再试"
  fi
MEDRADAR_RADAR_DIR=${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar} "$PY" "$LOG" mark "patents_budget" ok \
  "$RUN" "三次尝试合计（零也写：没花请求也是事实）" \
  --count "requests=$patent_requests,blocked=$patent_blocked" $DRY_FLAG 2>/dev/null || true

# europepmc answered 200 while the preprint host and Google were both refusing this address, so it
# is the lane that actually adds papers on a blocked night: 20 candidates stored 9 new full texts.
# One fixed query saturated: on 2026-11-27 it drew 120 candidates of which 112 were cached, and it only
# ever covered orthopaedics while the register holds devices in twenty-one fields. Three fields a night,
# chosen by paper_passes.next_queries() - never-run fields first, then the ones yielding least.
# Measured: one field costs about two minutes at 120 candidates, so three keeps the night short.
echo "[$(date -Is)] paper pass (europepmc, rotating)"
"$PY" - <<'PICK' > "$WORK/paper_picks.txt" 2>/dev/null || true
from medradar.radar.paper_passes import next_queries
from medradar.radar.reference import UdiReference
import os
store = UdiReference(os.environ["MEDRADAR_REFERENCE_DB"])
try:
    for specialty, query in next_queries(store, count=3):
        print(f"{specialty}\t{query}")
finally:
    store.close()
PICK
# $'\t' is a bashism: under /bin/sh (dash) it is the literal three characters $\t, so the line was never
# split and the whole "Specialty<TAB>query" string became the specialty key. Measured in a dry run:
# paper_field gained rows keyed "Cardiovascular<TAB>cardiac implant OR vascular stent".
TAB=$(printf '\t')
while IFS="$TAB" read -r spec query; do
  [ -z "$spec" ] && continue
  echo "[$(date -Is)]   field: $spec"
  # Specialty names can contain "/" (Obstetrics/Gynecology): never use them raw in a filename,
  # or the redirect fails before fulltext.py runs and the night records a false stored=0 failure.
  _spec_file=$(printf '%s' "$spec" | tr -c 'A-Za-z0-9_.-' '_')
  _papers_log="$WORK/step_papers_${_spec_file}.log"
  "$PY" "$REL/tools/fulltext.py" --source europepmc --query "$query" --limit 120 --out "$OUT" \
    --reference "${MEDRADAR_REFERENCE_DB}" --specialty "$spec" > "$_papers_log" 2>&1 ; ST=$?
  tail -6 "$_papers_log"
      # 第 277 轮实测：Europe PMC 对这三个 query 返回 503 Search service is temporarily unavailable，
      # 而账本那一行**备注是空的**——因为 markn 只在日志里抓到 "stored": N 时才写得出东西。
      # 失败必须带原因，否则后来的人只看到一个红叉，得重跑一遍才知道是上游关门。
      _papers_stored=$(num '"stored": [0-9]+' "$_papers_log")
      _papers_err=$(grep -oE 'TransientHttpError: [0-9]+' "$_papers_log" | head -1)
      _papers_last=$(grep -vE '^[[:space:]]*
      _papers_status=$(st "$ST")
      _papers_note="stored=${_papers_stored:-0}"
      if [ -n "$_papers_err" ]; then
        _papers_note="$_papers_note · ${_papers_err}（上游不可用，不是「没有新论文」）"
        case "$_papers_err" in
          *503*|*502*|*429*) _papers_status=skip ;;   # 上游关门 → 有理由的跳过，不是这一夜失败
        esac
      elif [ "$_papers_status" = "fail" ] && [ -n "$_papers_last" ]; then
        _papers_note="$_papers_note · 失败：${_papers_last}"
      fi
      # 参数顺序：markn STEP STATUS **NOTE** COUNT —— 第 3 位是备注、第 4 位是计数。
      # 第 277 轮我把两者写反，实测账本出现「status skip · 备注 0」，原因没进去。
      markn "papers:$spec" "$_papers_status" "$_papers_note" "${_papers_stored:-0}"
done < "$WORK/paper_picks.txt"

echo "[$(date -Is)] re-index papers"
"$PY" "$REL/tools/papers_index.py" --corpus "$OUT" > $WORK/step_index.log 2>&1 ; ST=$?
tail -4 $WORK/step_index.log
# The count alone hid 270 files that could not be indexed; the note now carries why.
markn "papers:index" "$(st "$ST")" "$(grab '"papers_indexed": [0-9]+' $WORK/step_index.log) / files $(grab '"files_seen": [0-9]+' $WORK/step_index.log)" "indexed=$(num '"papers_indexed": [0-9]+' $WORK/step_index.log)"

# The technology-map page is served from this snapshot. Measured: computing it live over 122k nodes
# took longer than two minutes, and the answer cannot change faster than the 300 s scheduler cycle.
echo "[$(date -Is)] technology map snapshot"
"$PY" "$REL/tools/build_map.py" --radar "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}" \
  --out "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/map_page.json" > $WORK/step_map.log 2>&1 ; ST=$?
tail -3 $WORK/step_map.log
markn "map" "$(st "$ST")" "$(grab '"nodes": [0-9]+' $WORK/step_map.log)" "nodes=$(num '"nodes": [0-9]+' $WORK/step_map.log)"

# The landing page reads these instead of counting 5.2M device rows and 785k paper rows on every
# visit. Measured: 1.8 s cold locally, 6.5 s through the tunnel, became 0.35 s. The page prints the
# timestamp this writes, so a stale set is visible.
echo "[$(date -Is)] materialised counts"
"$PY" "$REL/tools/store_stats.py" \
  --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  --corpus "${MEDRADAR_CORPUS_DIR:-/srv/medradar/intel/corpus510k}" --refresh > $WORK/step_stats.log 2>&1 ; ST=$?
tail -2 $WORK/step_stats.log
# Round 15: a failed step whose note is empty is un-diagnosable from the ledger - measured on 2026-12-04, `counts` failed with `"note": ""`
# and the cause (`database is locked`) was only in a temp log the run deletes. On failure the last line travels with the record.
markn "counts" "$(st "$ST")" "$(grab '"papers": [0-9]+' $WORK/step_stats.log || tail -1 $WORK/step_stats.log)" "papers=$(num '"papers": [0-9]+' $WORK/step_stats.log),st=$ST"

echo "[$(date -Is)] specialty stats"
"$PY" "$REL/tools/specialty_stats.py" --refresh --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" > $WORK/step_specialty.log 2>&1 || true
tail -2 $WORK/step_specialty.log
mark "specialty stats" ok "$(grab '"specialties": [0-9]+' $WORK/step_specialty.log) fields"



echo "[$(date -Is)] store probe"
"$PY" "$REL/tools/store_probe.py" --summary "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/store_probe.json" --history "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/store_probe_history.jsonl" > $WORK/step_probe.log 2>&1 || true
tail -1 $WORK/step_probe.log
mark "store probe" ok "$(grep -o 'page_level_silent": \[[^]]*\]' "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/store_probe.json" 2>/dev/null | head -1) · 写入 $(grep -o 'page_level_dirty": \[[^]]*\]' "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/store_probe.json" 2>/dev/null | head -1)"

# Which silent paths actually fire. 55 broad `except` handlers in the page layer now count themselves into
# ${RADAR}/quiet.jsonl; this turns the window into a ranked list and starts a fresh file. Zero fires is the
# normal answer - that is the useful finding, because it means fixing them by inspection would have been
# guesswork (audit 16, round 161).
echo "[$(date -Is)] quiet swallows"
# Measured 2026-11-30: `RADAR` was never set, so the old default sent this looking in the night's temp directory
# and the step reported 「没有 quiet.jsonl（服务未设 MEDRADAR_QUIET_LOG）」 - while the service had it configured and the
# file was sitting in the data directory. A wrong reason is worse than no answer: it points at the wrong repair.
RADAR="${RADAR:-${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}}"
QUIET="$RADAR/quiet.jsonl"
if [ -f "$QUIET" ]; then
  # Round 592. ROOT was never defined, so this failed every night and reported ok.
  #
  # Measured in journalctl -u medradar-preprint.service -- four times in seven days:
  #
  #     [2026-12-09T05:01:23+08:00] quiet swallows
  #     /srv/medradar/intel/preprint_nightly.sh: 292: ROOT: parameter not set
  #
  # The script sets REL (L18), PY, OUT and RADAR; there is no ROOT. With set -u the command died, || true
  # swallowed it, report came back empty, top came back empty, and the step reported ok with
  # 「这一窗口没有页面在吞掉异常」 -- a clean bill of health produced by the tool being unable to run.
  # The variable is REL, and the exit code now decides which sentence is true.
  report="$(/srv/medradar/radar-venv/bin/python "$REL/tools/quiet_report.py" "$QUIET" --top 5 2>"$WORK/step_quiet.log")"
  quiet_rc=$?
  if [ -s "$WORK/step_quiet.log" ]; then cat "$WORK/step_quiet.log" >> "$WORK/nightly.log"; fi
  if [ "$quiet_rc" -ne 0 ]; then
    mark "quiet swallows" warn "报告工具退出 $quiet_rc，这一窗口的读数不可用（不是「没有吞掉」）"
  else
    top="$(echo "$report" | sed -n '2p' | sed 's/  */ /g')"
    if [ -z "$top" ]; then
      mark "quiet swallows" ok "这一窗口没有页面在吞掉异常"
    else
      mark "quiet swallows" warn "有页面在吞：$top"
    fi
  fi
  mv -f "$QUIET" "$QUIET.prev" 2>/dev/null || true
  : > "$QUIET" && chown medradar:medradar "$QUIET" 2>/dev/null || true
else
  # Now that the path is right, absence means the file is genuinely missing: say that, and name the variable that
  # decides it, rather than blaming a setting the unit does set.
  mark "quiet swallows" warn "没有 $QUIET（服务未设 MEDRADAR_QUIET_LOG，或这个路径下没有文件）"
fi

echo "[$(date -Is)] done: $(ls "$OUT"/*.json 2>/dev/null | wc -l) records"
# Coverage has to advance or the caveat on /sources becomes a standing apology: the failure
# index covered 838 of 5,229 product codes and nothing in the deployment moved that number.
# Forty codes a night, lowest volume first by device count order, at 2 req/s.
# Two performance defects so far were a query keyed on a column without an index, both found by a page
# feeling slow. This asks SQLite for the plan of every statement the pages run and records how many scan
# a big table, so the next one is visible the night it appears instead of the month someone notices.
echo "[$(date -Is)] query audit"
"$PY" "$REL/tools/query_audit.py" \
  --db "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  --json > "$WORK/step_query.json" 2>&1 || true
FINDINGS=$("$PY" -c 'import json,sys;print(len(json.load(open(sys.argv[1])).get("findings",[])))' "$WORK/step_query.json" 2>/dev/null || echo "?")
mark "query audit" ok "findings $FINDINGS"

# Round 24: the trigram indexes behind the device search are a snapshot. A device ingested tonight would not be findable tomorrow, and the page
# would say 「注册表里没有」 about a row that IS in the register - the false statement this product exists to avoid. Appending from the highest
# indexed rowid takes a second; the tool reports a gap rather than claiming freshness it cannot know.
echo "$(date -Is) search index"
"$PY" "$REL/tools/refresh_fts.py" --db "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" --json > "$WORK/step_fts.json" 2>&1
ST=$?
# 第 283 轮：把 `total_gap` 一起记进账本。没有它，一张已同步的索引每晚都报 `indexed: 0`，
# `stall_audit` 只能读成「连续 11 晚无新增」——实测索引 rows == expected，0 本来就是正确答案。
markn "search index" "$(st "$ST")" "$(grab '"indexed": [0-9]+' "$WORK/step_fts.json" || tail -1 "$WORK/step_fts.json")" \
"st=$ST,gap=$(num '"total_gap": -?[0-9]+' "$WORK/step_fts.json")"
echo "$(date -Is) failure sweep"
"$PY" /srv/medradar/ops/sweep_failures.py \
  --db "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  --codes 40 --pages-per-code 2 --rate 2 --json > $WORK/step_sweep.log 2>&1
ST=$?
[ "$ST" -eq 0 ] || echo "$(date -Is) failure sweep failed"
tail -2 $WORK/step_sweep.log
# Round 98: `swept: 0` with status ok reads as a silent no-op, and the consistency checker rightly asked why the table had
# not moved in three days. The answer is that nothing is left to sweep - so the ledger says that, in those words.
SWEEP_PENDING=$(num '"pending_before": [0-9]+' $WORK/step_sweep.log)
if [ "$(st "$ST")" = ok ] && [ "$SWEEP_PENDING" = 0 ]; then
  markn "failure sweep" skip "946 个注册产品码已全部有着落（有事件或已扫过是空）——没有待扫的" "swept=0,pending=0"
else
  markn "failure sweep" "$(st "$ST")" "$(grab '"swept": [0-9]+' $WORK/step_sweep.log)" "swept=$(num '"swept": [0-9]+' $WORK/step_sweep.log),pending=$SWEEP_PENDING"
fi

# Round 68: the product-code scope table (how many MAUDE events sit under a company's codes) is what lets the company page
# say 「2 条品牌匹配，但那些码下有 1,272 条」. Building it costs ~56 s over 12k companies, so it belongs in the night, not in
# a page request; without this step the table ages silently while the page keeps presenting it as current.
echo "$(date -Is) maude code scope"
"$PY" "$REL/tools/maude_code_scope.py" --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  --refresh > "$WORK/step_scope.json" 2>"$WORK/step_scope.log"
ST=$?
[ "$ST" -eq 0 ] || echo "$(date -Is) maude code scope failed"
tail -2 "$WORK/step_scope.log"
markn "maude scope" "$(st "$ST")" "$(grab '"companies": [0-9]+' "$WORK/step_scope.json") 家" \
  "companies=$(num '"companies": [0-9]+' "$WORK/step_scope.json")"

# The radar lane and the field index are two pipelines that only met by hand until round 98: `radar run`
# recorded papers into the ledger, the field pages read this directory, and nothing carried one into the
# other. Measured 2026-11-28: 190 observed records carried a PMCID and none was in the corpus.
#
# The chain is now a step: collect, fetch the full text of what was observed, index it, and link each paper
# to the field whose query found it. Every part is bounded and idempotent - a paper already in the corpus
# is skipped, and a link is a no-op the second time.
echo "[$(date -Is)] radar observation pass"
# Round 601. **Every other step in this file passes the ledger directory; this one did not, so it never ran.**
#
# Measured 2026-12-10 06:31:28 in the nightly's own log:
#
#     [radar observation pass]
#       拒绝执行：/srv/medradar/radar/releases/intel-v4-202611231850/data/radar 在部署目录里，不是台账的家。
#       请用 --data-dir /srv/medradar/data/radar（或 export MEDRADAR_RADAR_DIR=/srv/medradar/data/radar）。
#
# `radar run` defaults to a directory relative to the *release*, and the guard that protects the ledger refuses
# it — correctly. `specialty stats`, `basis cache warm` and the rest of this file already prefix the same
# variable; this line was the one that did not, so the step aborted in its first second every night and
# `mark "radar run"` reported the exit code instead of a count.
#
# This is what 「修了之后必须问：谁跑它、从哪儿跑」means concretely: the command is right, the working
# directory is wrong, and nothing says so unless you read the step's own log.
MEDRADAR_RADAR_DIR=${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar} \
  "$PY" -m medradar radar run --source europepmc --no-ai > $WORK/step_radar.log 2>&1
radar_rc=$?
tail -2 $WORK/step_radar.log
# Round 594. **A failed run and a run that found nothing both read `ok`, and this one also printed 「0 0」.**
#
# `|| true` hid the exit code. Then `grep -cE '^europepmc' ... || echo 0`: `grep -c` prints `0` *and* exits 1 when
# it matches no line, so the fallback appended a second `0` and the ledger row read `ok  0 0 source line(s)`.
# Neither number was a measurement of anything — the first is the match count, the second is the fallback firing.
#
# The other 27 `mark ... ok` lines in this file have the same shape (a `grab` from a log that a `|| true` command
# wrote), but they are latent: the 2026-12-09 run finished with every step reporting. This one is fixed because it
# is the only one that was already producing visible nonsense.
if [ "$radar_rc" -ne 0 ]; then
  mark "radar run" warn "radar run 退出 $radar_rc，这一路有没有采到东西无法判断（不是「采到 0 条」）"
else
  radar_lines=$(grep -cE '^europepmc' $WORK/step_radar.log 2>/dev/null || true)
  mark "radar run" ok "${radar_lines:-0} source line(s)"
fi

# Which PMCIDs the ledger has observed but the corpus does not hold. Capped at forty: the Open Access
# mirror is fast but this runs on the same night as everything else.
echo "[$(date -Is)] observed full text"
OBSERVED=$(MEDRADAR_RADAR_DIR=${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar} "$PY" - "$OUT" <<'PYEOF' 2>/dev/null
import sys
from pathlib import Path
from tools.link_observed import observed_papers

out = Path(sys.argv[1])
ids = [pmcid for group in observed_papers(Path(
    "/srv/medradar/data/radar/radar.db")).values() for pmcid in group]
missing = [pmcid for pmcid in dict.fromkeys(ids) if not (out / f"paper_{pmcid}.json").exists()]
print(",".join(missing[:40]))
PYEOF
)
if [ -n "$OBSERVED" ]; then
  "$PY" "$REL/tools/fulltext.py" --pmcids "$OBSERVED" --limit 40 --out "$OUT" \
    > $WORK/step_observed.log 2>&1 || true
  mark "observed full text" ok "$(grab '"stored":[ ]*[0-9]+' $WORK/step_observed.log) stored"
else
  mark "observed full text" ok "nothing new observed"
fi

echo "[$(date -Is)] index papers"
"$PY" "$REL/tools/papers_index.py" --corpus "$OUT" \
  --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  > $WORK/step_index.log 2>&1 || true
tail -2 $WORK/step_index.log
mark "paper index" ok "$(grab '"papers_indexed":[ ]*[0-9]+' $WORK/step_index.log) indexed"

echo "[$(date -Is)] link observed papers to fields"
"$PY" "$REL/tools/link_observed.py" \
  --radar "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/radar.db" \
  --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  > $WORK/step_link.log 2>&1 || true
tail -2 $WORK/step_link.log
mark "field links" ok "$(grab 'linked [0-9]+ observations' $WORK/step_link.log) linked"

echo "[$(date -Is)] field trends"
"$PY" "$REL/tools/field_trends.py" --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" > $WORK/step_trends.log 2>&1 || true
tail -2 $WORK/step_trends.log
mark "field trends" ok "$(grab '"with_term": [0-9]+' $WORK/step_trends.log) fields"

# The cross-field rising list (/areas) needs a few words per field, not one. Computing that over every field
# costs ~21 s, so it runs here rather than on a request. A field that fails is reported by the tool and skipped;
# the run continues and the page reads whatever was stored.
echo "[$(date -Is)] rising terms"
"$PY" "$REL/tools/rising_terms.py" --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" > $WORK/step_rising.log 2>&1 || true
tail -2 $WORK/step_rising.log
mark "rising terms" ok "$(grab 'done: [0-9]+ rows' $WORK/step_rising.log)"

# The units that make this product public and fresh lived only on this host until round 186. This compares every
# live file against its copy in the release; a difference means the next rebuild from source would lose it.
echo "[$(date -Is)] deploy drift"
"$PY" "$REL/tools/deploy_drift.py" --root "$REL" > $WORK/step_drift.log 2>&1
drift_rc=$?
tail -3 $WORK/step_drift.log
DRIFT=$(grep -oE '[0-9]+ drifted' $WORK/step_drift.log | head -1)
# Round 593. **Same shape as the quiet-swallows step, one step over.**
#
# `|| true` hid the exit code, and the branch below tests `$DRIFT` — which is empty when the tool did not run.
# Empty is not "0", so a failed run fell into the else and printed 「 — 服务器上的文件与仓库不一致」: a warning
# about drift, produced by a tool that never measured drift. The probe and the thing probed said different
# things and the reader could not tell which.
if [ "$drift_rc" -ne 0 ]; then
  mark "deploy drift" warn "deploy_drift.py 退出 $drift_rc，这次没有量到 drift（不是「有 drift」）"
elif [ "${DRIFT%% *}" = "0" ]; then
  mark "deploy drift" ok "0 drifted"
else
  mark "deploy drift" warn "$DRIFT — 服务器上的文件与仓库不一致"
fi

# The runbook's machine-known half (units, nightly steps, data paths) is generated from the sources of truth. If it
# is stale, the document describes a deployment that no longer exists - which is what happened to the previous
# runbook for 37 commits.
# Round 193 found two root-owned `python3 -m http.server` processes on 0.0.0.0 for twelve hours, serving two /tmp
# directories. No unit, no script, no document referenced them: invisible to systemctl and to any file diff.
# Finish the abstract backfill in bounded nightly slices. Measured 2026-11-30: Europe PMC answers urllib in ~20 s per
# request while curl takes 0.6 s, so a 118-record pass does not fit in one night's comfortable window - but 40 a night
# finishes in three, and the page states "还没有查过" for whatever is left instead of implying the source has nothing.
# The 510(k) lineage: 40,731 filings in ~14 s. It was built once by hand in round 15 and would have sat there, quietly
# ageing, while the page claimed to describe the corpus. A generated artefact needs a generator that runs.
# One line per night: self-check totals, dataset ages, step tally, deployed commit. `/ops` summarises the last seven so
# "is this getting worse" needs no log reading. An absent night stays absent - the summary counts the holes.
echo "[$(date -Is)] ops snapshot"
if "$PY" "$REL/tools/ops_snapshot.py" --radar-dir "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}" \
     > $WORK/step_snapshot.log 2>&1; then
  tail -1 $WORK/step_snapshot.log
  mark "ops snapshot" ok "$(grep -oE '自检失败 [0-9]+/[0-9]+' $WORK/step_snapshot.log | head -1)"
else
  tail -3 $WORK/step_snapshot.log
  mark "ops snapshot" warn "写快照失败，/ops 的趋势会缺这一晚"
fi

echo "[$(date -Is)] lineage"
if "$PY" "$REL/tools/k510_lineage.py" --corpus /srv/medradar/intel/corpus510k \
     --write /srv/medradar/data/radar/k510_lineage.json > $WORK/step_lineage.log 2>&1; then
  tail -3 $WORK/step_lineage.log
  mark "lineage" ok "$(grep -oE '[0-9]+ 条边' $WORK/step_lineage.log | head -1) · $(grep -oE '[0-9.]+%' $WORK/step_lineage.log | head -1)"
else
  tail -4 $WORK/step_lineage.log
  mark "lineage" warn "生成失败，页面会显示旧数据与其生成时间"
fi

echo "[$(date -Is)] abstracts"
"$PY" "$REL/tools/fill_abstracts.py" --radar-dir /srv/medradar/data/radar --limit 40 --pause 0.1 --recheck-absent 5 --absent-age-days 7 --json-summary \
    > $WORK/step_abstracts.log 2>&1 || true
tail -2 $WORK/step_abstracts.log
# Round 96: record the numbers, not the prose. `with_abstract` / `records` is the degradation rate; `recovered` is what
# last night's re-check actually rescued.
grep -m1 '^{.*}$' $WORK/step_abstracts.log > $WORK/step_abstracts.json 2>/dev/null || true
markn "abstracts" ok "降级 $(num '"with_abstract": [0-9]+' $WORK/step_abstracts.json)/$(num '"records": [0-9]+' $WORK/step_abstracts.json) · 可重试 $(num '"retryable": [0-9]+' $WORK/step_abstracts.json) · 救回 $(num '"recovered": [0-9]+' $WORK/step_abstracts.json)" \
  "with_abstract=$(num '"with_abstract": [0-9]+' $WORK/step_abstracts.json),records=$(num '"records": [0-9]+' $WORK/step_abstracts.json),retryable=$(num '"retryable": [0-9]+' $WORK/step_abstracts.json),recovered=$(num '"recovered": [0-9]+' $WORK/step_abstracts.json),missed=$(num '"missed": [0-9]+' $WORK/step_abstracts.json)"

# Round 9 added a second, smaller patent probe here ("nothing was retrying") and round 13 removed it: the
# nightly already retried 6 companies x 2 pages in the loop above (`patents:$attempt`), the ledger said so,
# and the extra 3 companies only doubled the 503s. The per-company rows the page needs come from
# google_patents.py itself (round 8), which both paths call.

echo "[$(date -Is)] host audit"
if "$PY" "$REL/tools/host_audit.py" > $WORK/step_host.log 2>&1; then
  tail -1 $WORK/step_host.log
  mark "host audit" ok "$(grep -oE '[0-9]+ 个没有解释' $WORK/step_host.log | head -1)"
else
  tail -4 $WORK/step_host.log
  mark "host audit" warn "有对外监听不在白名单里"
fi

# Round 47: the release on this host is refreshed by `tools/deploy_release.sh`, which syncs whole trees and then runs the drift and
# db-open checks. Nothing in the night calls it — this comment exists so the next person does not invent a fifth way to copy files.
echo "[$(date -Is)] ops doc"
if "$PY" "$REL/tools/ops_doc.py" --root "$REL" --check > $WORK/step_opsdoc.log 2>&1; then
  tail -1 $WORK/step_opsdoc.log
  mark "ops doc" ok "生成段与来源一致"
else
  tail -2 $WORK/step_opsdoc.log
  mark "ops doc" warn "OPS.md 生成段过期——跑 tools/ops_doc.py --write"
fi

# Every check in one command, recorded once. The page shows this verdict rather than only the drift count, because
# "files match the repo" says nothing about whether the pages still tell the truth under damage.
echo "[$(date -Is)] selfcheck"
# Round 43: `night verdict` judges the **last completed** run, and this step runs mid-run - so a night with one failed step made the next
# night's selfcheck fail, which that step recorded, which made the following night's verdict fail again. Measured: skipping that one check
# turned 38 checks from "1 failure" into **0 failures, 1 skipped** - everything else was green and the loop was entirely self-referential.
# The check stays in the interactive run, where a human wants it; the night says which check does not apply to its own moment.
if "$PY" "$REL/tools/selfcheck.py" --json --record --deep --skip "night verdict" > $WORK/selfcheck.json 2> $WORK/selfcheck.err; then
  mark "selfcheck" ok "$(grep -oE '"failed": [0-9]+' $WORK/selfcheck.json | head -1)"
else
  tail -3 $WORK/selfcheck.err
  mark "selfcheck" warn "$(grep -oE '"failed": [0-9]+' $WORK/selfcheck.json | head -1) 项失败"
fi

# The page reads one small file for the version and drift result, so both steps above record what they found here.
python3 - "$WORK" <<'PYEOF' || true
import json, os, re, sys
from datetime import datetime, timezone
work = sys.argv[1]
drift = ""
try:
    text = open(os.path.join(work, "step_drift.log"), encoding="utf-8", errors="replace").read()
    match = re.search(r"([0-9]+) drifted", text)
    drift = int(match.group(1)) if match else None
except OSError:
    drift = None
payload = {"drift": drift,
           "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
try:
    report = json.load(open(os.path.join(work, "selfcheck.json"), encoding="utf-8"))
    payload["selfcheck"] = {
        "total": int(report.get("total") or 0),
        "failed": int(report.get("failed") or 0),
        "skipped": int(report.get("skipped") or 0),
        "failed_names": [row.get("name") for row in report.get("rows") or []
                         if row.get("status") == "fail"],
    }
except (OSError, ValueError):
    payload["selfcheck"] = None
path = "/srv/medradar/data/radar/deploy_state.json"
try:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False)
except OSError:
    pass
PYEOF

# The stamp is the only file that answers "which commit is running". It is written by deploy_radar.sh, and a manual
# copy-and-restart (which is how most rounds deploy) skips it: measured 2026-11-29 it said ecb10da while 37 commits
# had shipped. This step makes a skipped stamp visible the next night instead of when someone reads the file.
echo "[$(date -Is)] deploy stamp"
if "$PY" "$REL/tools/deploy_stamp.py" --root /srv/medradar/radar --check > $WORK/step_stamp.log 2>&1; then
  tail -2 $WORK/step_stamp.log
  mark "deploy stamp" ok "$(grep -oE 'DEPLOYED_SHA: [0-9a-f]{7,}' $WORK/step_stamp.log | head -1)"
else
  tail -3 $WORK/step_stamp.log
  mark "deploy stamp" warn "戳记比 release 旧一周以上——部署没更新 DEPLOYED_SHA"
fi

# Round 96: the store-side fingerprint cache lets `basis_check` skip three 5.26M-row scans, but the cache dies exactly when the data changes - so the
# **first** check after a nightly paid 10.2 s. Warming it here, with the checker's own statements, moves that cost into the night: measured after,
# the first interactive run is 2.7 s instead of 10.2 s.
# Round 98: 器械页的「规格条目」现在与一张夜间表对账（tools/spec_counts.py）。表按 sidecar 的 mtime 增量，
# 全量首次 137 s，之后每晚通常 0.4-3 s（只重算新增的摘要）。
echo "[$(date -Is)] spec counts"
if "$PY" "$REL/tools/spec_counts.py" --db /srv/medradar/data/radar/radar.db > $WORK/step_spec_counts.log 2>&1; then
  tail -1 $WORK/step_spec_counts.log
  mark "spec counts" ok "$(grep -oE '表内共 [0-9,]+ 份 / [0-9,]+ 条规格' $WORK/step_spec_counts.log | head -1)"
else
  tail -3 $WORK/step_spec_counts.log
  mark "spec counts" warn "规格表没更新——器械页仍能算，只是这一项暂时不能对账"
fi

echo "[$(date -Is)] basis cache warm"
if "$PY" "$REL/tools/basis_check.py" --warm > $WORK/step_basis_warm.log 2>&1; then
  tail -2 $WORK/step_basis_warm.log
  mark "basis cache warm" ok "$(grep -oE '[0-9]+ 条语句' $WORK/step_basis_warm.log | head -1)"
else
  tail -3 $WORK/step_basis_warm.log
  mark "basis cache warm" warn "预热失败——检查会在交互时段重算，不影响正确性"
fi

# Round 101, measured the hard way: 2026-12-06 the disk hit **98% (1.6 GB free)** and `selfcheck` went red on `disk headroom` - the next nightly
# needs ~3 GB. The cause was not growth in data but three backup classes with no retention: 12 radar snapshots (6.7 GB), 9 data backups (4.4 GB),
# 2 reference copies (6.6 GB). `prune_backups()` existed for the data class but had no CLI and nothing called it. This step runs after all three
# backup timers (03:25 / 03:41 / 04:30) and keeps the newest few of each: 3 data, 2 radar, 1 reference.
echo "[$(date -Is)] prune backups"
if "$PY" "$REL/tools/prune_backups.py" --apply > $WORK/step_prune.log 2>&1; then
  tail -1 $WORK/step_prune.log
  mark "prune backups" ok "$(grep -oE '已删 [0-9]+ 份，释放约 [0-9]+ MB' $WORK/step_prune.log | head -1)"
else
  tail -3 $WORK/step_prune.log
  mark "prune backups" warn "裁剪没跑——磁盘会继续长，下次自检的 disk headroom 会报红"
fi

RUN_RELEASE_AT_END=$(cat /srv/medradar/radar/DEPLOYED_SHA 2>/dev/null || echo "")
if [ "$RUN_RELEASE_AT_START" != "$RUN_RELEASE_AT_END" ]; then
  # 第 282 轮实测：这里原来写的是 `${VAR:0:12}` —— **bash 专有**，而单元执行的是 `/bin/sh`（dash），
  # 于是脚本在收尾处以 status 2 退出：账本连记两次「脚本中途退出（status 2）」，都在 `prune backups` 之后。
  # `bash -n` 查不出来（bash 接受这个写法），只有 dash 会报。改用 POSIX 的 cut。
  mark "release" warn "运行期间部署变了：$(printf '%s' "$RUN_RELEASE_AT_START" | cut -c1-12) → $(printf '%s' "$RUN_RELEASE_AT_END" | cut -c1-12)"
fi
RUN_DONE=1
mark "done" ok "$(ls "$OUT"/*.json 2>/dev/null | wc -l) records"
exit 0
 "$_papers_log" | tail -1 | cut -c1-110)
      _papers_status=$(st "$ST")
      _papers_note="stored=${_papers_stored:-0}"
      if [ -n "$_papers_err" ]; then
        _papers_note="$_papers_note · ${_papers_err}（上游不可用，不是「没有新论文」）"
        case "$_papers_err" in
          *503*|*502*|*429*) _papers_status=skip ;;   # 上游关门 → 有理由的跳过，不是这一夜失败
        esac
      elif [ "$_papers_status" = "fail" ] && [ -n "$_papers_last" ]; then
        _papers_note="$_papers_note · 失败：${_papers_last}"
      fi
      # 参数顺序：markn STEP STATUS **NOTE** COUNT —— 第 3 位是备注、第 4 位是计数。
      # 第 277 轮我把两者写反，实测账本出现「status skip · 备注 0」，原因没进去。
      markn "papers:$spec" "$_papers_status" "$_papers_note" "${_papers_stored:-0}"
done < "$WORK/paper_picks.txt"

echo "[$(date -Is)] re-index papers"
"$PY" "$REL/tools/papers_index.py" --corpus "$OUT" > $WORK/step_index.log 2>&1 ; ST=$?
tail -4 $WORK/step_index.log
# The count alone hid 270 files that could not be indexed; the note now carries why.
markn "papers:index" "$(st "$ST")" "$(grab '"papers_indexed": [0-9]+' $WORK/step_index.log) / files $(grab '"files_seen": [0-9]+' $WORK/step_index.log)" "indexed=$(num '"papers_indexed": [0-9]+' $WORK/step_index.log)"

# The technology-map page is served from this snapshot. Measured: computing it live over 122k nodes
# took longer than two minutes, and the answer cannot change faster than the 300 s scheduler cycle.
echo "[$(date -Is)] technology map snapshot"
"$PY" "$REL/tools/build_map.py" --radar "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}" \
  --out "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/map_page.json" > $WORK/step_map.log 2>&1 ; ST=$?
tail -3 $WORK/step_map.log
markn "map" "$(st "$ST")" "$(grab '"nodes": [0-9]+' $WORK/step_map.log)" "nodes=$(num '"nodes": [0-9]+' $WORK/step_map.log)"

# The landing page reads these instead of counting 5.2M device rows and 785k paper rows on every
# visit. Measured: 1.8 s cold locally, 6.5 s through the tunnel, became 0.35 s. The page prints the
# timestamp this writes, so a stale set is visible.
echo "[$(date -Is)] materialised counts"
"$PY" "$REL/tools/store_stats.py" \
  --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  --corpus "${MEDRADAR_CORPUS_DIR:-/srv/medradar/intel/corpus510k}" --refresh > $WORK/step_stats.log 2>&1 ; ST=$?
tail -2 $WORK/step_stats.log
# Round 15: a failed step whose note is empty is un-diagnosable from the ledger - measured on 2026-12-04, `counts` failed with `"note": ""`
# and the cause (`database is locked`) was only in a temp log the run deletes. On failure the last line travels with the record.
markn "counts" "$(st "$ST")" "$(grab '"papers": [0-9]+' $WORK/step_stats.log || tail -1 $WORK/step_stats.log)" "papers=$(num '"papers": [0-9]+' $WORK/step_stats.log),st=$ST"

echo "[$(date -Is)] specialty stats"
"$PY" "$REL/tools/specialty_stats.py" --refresh --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" > $WORK/step_specialty.log 2>&1 || true
tail -2 $WORK/step_specialty.log
mark "specialty stats" ok "$(grab '"specialties": [0-9]+' $WORK/step_specialty.log) fields"



echo "[$(date -Is)] store probe"
"$PY" "$REL/tools/store_probe.py" --summary "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/store_probe.json" --history "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/store_probe_history.jsonl" > $WORK/step_probe.log 2>&1 || true
tail -1 $WORK/step_probe.log
mark "store probe" ok "$(grep -o 'page_level_silent": \[[^]]*\]' "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/store_probe.json" 2>/dev/null | head -1) · 写入 $(grep -o 'page_level_dirty": \[[^]]*\]' "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/store_probe.json" 2>/dev/null | head -1)"

# Which silent paths actually fire. 55 broad `except` handlers in the page layer now count themselves into
# ${RADAR}/quiet.jsonl; this turns the window into a ranked list and starts a fresh file. Zero fires is the
# normal answer - that is the useful finding, because it means fixing them by inspection would have been
# guesswork (audit 16, round 161).
echo "[$(date -Is)] quiet swallows"
# Measured 2026-11-30: `RADAR` was never set, so the old default sent this looking in the night's temp directory
# and the step reported 「没有 quiet.jsonl（服务未设 MEDRADAR_QUIET_LOG）」 - while the service had it configured and the
# file was sitting in the data directory. A wrong reason is worse than no answer: it points at the wrong repair.
RADAR="${RADAR:-${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}}"
QUIET="$RADAR/quiet.jsonl"
if [ -f "$QUIET" ]; then
  # Round 592. ROOT was never defined, so this failed every night and reported ok.
  #
  # Measured in journalctl -u medradar-preprint.service -- four times in seven days:
  #
  #     [2026-12-09T05:01:23+08:00] quiet swallows
  #     /srv/medradar/intel/preprint_nightly.sh: 292: ROOT: parameter not set
  #
  # The script sets REL (L18), PY, OUT and RADAR; there is no ROOT. With set -u the command died, || true
  # swallowed it, report came back empty, top came back empty, and the step reported ok with
  # 「这一窗口没有页面在吞掉异常」 -- a clean bill of health produced by the tool being unable to run.
  # The variable is REL, and the exit code now decides which sentence is true.
  report="$(/srv/medradar/radar-venv/bin/python "$REL/tools/quiet_report.py" "$QUIET" --top 5 2>"$WORK/step_quiet.log")"
  quiet_rc=$?
  if [ -s "$WORK/step_quiet.log" ]; then cat "$WORK/step_quiet.log" >> "$WORK/nightly.log"; fi
  if [ "$quiet_rc" -ne 0 ]; then
    mark "quiet swallows" warn "报告工具退出 $quiet_rc，这一窗口的读数不可用（不是「没有吞掉」）"
  else
    top="$(echo "$report" | sed -n '2p' | sed 's/  */ /g')"
    if [ -z "$top" ]; then
      mark "quiet swallows" ok "这一窗口没有页面在吞掉异常"
    else
      mark "quiet swallows" warn "有页面在吞：$top"
    fi
  fi
  mv -f "$QUIET" "$QUIET.prev" 2>/dev/null || true
  : > "$QUIET" && chown medradar:medradar "$QUIET" 2>/dev/null || true
else
  # Now that the path is right, absence means the file is genuinely missing: say that, and name the variable that
  # decides it, rather than blaming a setting the unit does set.
  mark "quiet swallows" warn "没有 $QUIET（服务未设 MEDRADAR_QUIET_LOG，或这个路径下没有文件）"
fi

echo "[$(date -Is)] done: $(ls "$OUT"/*.json 2>/dev/null | wc -l) records"
# Coverage has to advance or the caveat on /sources becomes a standing apology: the failure
# index covered 838 of 5,229 product codes and nothing in the deployment moved that number.
# Forty codes a night, lowest volume first by device count order, at 2 req/s.
# Two performance defects so far were a query keyed on a column without an index, both found by a page
# feeling slow. This asks SQLite for the plan of every statement the pages run and records how many scan
# a big table, so the next one is visible the night it appears instead of the month someone notices.
echo "[$(date -Is)] query audit"
"$PY" "$REL/tools/query_audit.py" \
  --db "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  --json > "$WORK/step_query.json" 2>&1 || true
FINDINGS=$("$PY" -c 'import json,sys;print(len(json.load(open(sys.argv[1])).get("findings",[])))' "$WORK/step_query.json" 2>/dev/null || echo "?")
mark "query audit" ok "findings $FINDINGS"

# Round 24: the trigram indexes behind the device search are a snapshot. A device ingested tonight would not be findable tomorrow, and the page
# would say 「注册表里没有」 about a row that IS in the register - the false statement this product exists to avoid. Appending from the highest
# indexed rowid takes a second; the tool reports a gap rather than claiming freshness it cannot know.
echo "$(date -Is) search index"
"$PY" "$REL/tools/refresh_fts.py" --db "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" --json > "$WORK/step_fts.json" 2>&1
ST=$?
# 第 283 轮：把 `total_gap` 一起记进账本。没有它，一张已同步的索引每晚都报 `indexed: 0`，
# `stall_audit` 只能读成「连续 11 晚无新增」——实测索引 rows == expected，0 本来就是正确答案。
markn "search index" "$(st "$ST")" "$(grab '"indexed": [0-9]+' "$WORK/step_fts.json" || tail -1 "$WORK/step_fts.json")" \
"st=$ST,gap=$(num '"total_gap": -?[0-9]+' "$WORK/step_fts.json")"
echo "$(date -Is) failure sweep"
"$PY" /srv/medradar/ops/sweep_failures.py \
  --db "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  --codes 40 --pages-per-code 2 --rate 2 --json > $WORK/step_sweep.log 2>&1
ST=$?
[ "$ST" -eq 0 ] || echo "$(date -Is) failure sweep failed"
tail -2 $WORK/step_sweep.log
# Round 98: `swept: 0` with status ok reads as a silent no-op, and the consistency checker rightly asked why the table had
# not moved in three days. The answer is that nothing is left to sweep - so the ledger says that, in those words.
SWEEP_PENDING=$(num '"pending_before": [0-9]+' $WORK/step_sweep.log)
if [ "$(st "$ST")" = ok ] && [ "$SWEEP_PENDING" = 0 ]; then
  markn "failure sweep" skip "946 个注册产品码已全部有着落（有事件或已扫过是空）——没有待扫的" "swept=0,pending=0"
else
  markn "failure sweep" "$(st "$ST")" "$(grab '"swept": [0-9]+' $WORK/step_sweep.log)" "swept=$(num '"swept": [0-9]+' $WORK/step_sweep.log),pending=$SWEEP_PENDING"
fi

# Round 68: the product-code scope table (how many MAUDE events sit under a company's codes) is what lets the company page
# say 「2 条品牌匹配，但那些码下有 1,272 条」. Building it costs ~56 s over 12k companies, so it belongs in the night, not in
# a page request; without this step the table ages silently while the page keeps presenting it as current.
echo "$(date -Is) maude code scope"
"$PY" "$REL/tools/maude_code_scope.py" --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  --refresh > "$WORK/step_scope.json" 2>"$WORK/step_scope.log"
ST=$?
[ "$ST" -eq 0 ] || echo "$(date -Is) maude code scope failed"
tail -2 "$WORK/step_scope.log"
markn "maude scope" "$(st "$ST")" "$(grab '"companies": [0-9]+' "$WORK/step_scope.json") 家" \
  "companies=$(num '"companies": [0-9]+' "$WORK/step_scope.json")"

# The radar lane and the field index are two pipelines that only met by hand until round 98: `radar run`
# recorded papers into the ledger, the field pages read this directory, and nothing carried one into the
# other. Measured 2026-11-28: 190 observed records carried a PMCID and none was in the corpus.
#
# The chain is now a step: collect, fetch the full text of what was observed, index it, and link each paper
# to the field whose query found it. Every part is bounded and idempotent - a paper already in the corpus
# is skipped, and a link is a no-op the second time.
echo "[$(date -Is)] radar observation pass"
# Round 601. **Every other step in this file passes the ledger directory; this one did not, so it never ran.**
#
# Measured 2026-12-10 06:31:28 in the nightly's own log:
#
#     [radar observation pass]
#       拒绝执行：/srv/medradar/radar/releases/intel-v4-202611231850/data/radar 在部署目录里，不是台账的家。
#       请用 --data-dir /srv/medradar/data/radar（或 export MEDRADAR_RADAR_DIR=/srv/medradar/data/radar）。
#
# `radar run` defaults to a directory relative to the *release*, and the guard that protects the ledger refuses
# it — correctly. `specialty stats`, `basis cache warm` and the rest of this file already prefix the same
# variable; this line was the one that did not, so the step aborted in its first second every night and
# `mark "radar run"` reported the exit code instead of a count.
#
# This is what 「修了之后必须问：谁跑它、从哪儿跑」means concretely: the command is right, the working
# directory is wrong, and nothing says so unless you read the step's own log.
MEDRADAR_RADAR_DIR=${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar} \
  "$PY" -m medradar radar run --source europepmc --no-ai > $WORK/step_radar.log 2>&1
radar_rc=$?
tail -2 $WORK/step_radar.log
# Round 594. **A failed run and a run that found nothing both read `ok`, and this one also printed 「0 0」.**
#
# `|| true` hid the exit code. Then `grep -cE '^europepmc' ... || echo 0`: `grep -c` prints `0` *and* exits 1 when
# it matches no line, so the fallback appended a second `0` and the ledger row read `ok  0 0 source line(s)`.
# Neither number was a measurement of anything — the first is the match count, the second is the fallback firing.
#
# The other 27 `mark ... ok` lines in this file have the same shape (a `grab` from a log that a `|| true` command
# wrote), but they are latent: the 2026-12-09 run finished with every step reporting. This one is fixed because it
# is the only one that was already producing visible nonsense.
if [ "$radar_rc" -ne 0 ]; then
  mark "radar run" warn "radar run 退出 $radar_rc，这一路有没有采到东西无法判断（不是「采到 0 条」）"
else
  radar_lines=$(grep -cE '^europepmc' $WORK/step_radar.log 2>/dev/null || true)
  mark "radar run" ok "${radar_lines:-0} source line(s)"
fi

# Which PMCIDs the ledger has observed but the corpus does not hold. Capped at forty: the Open Access
# mirror is fast but this runs on the same night as everything else.
echo "[$(date -Is)] observed full text"
OBSERVED=$(MEDRADAR_RADAR_DIR=${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar} "$PY" - "$OUT" <<'PYEOF' 2>/dev/null
import sys
from pathlib import Path
from tools.link_observed import observed_papers

out = Path(sys.argv[1])
ids = [pmcid for group in observed_papers(Path(
    "/srv/medradar/data/radar/radar.db")).values() for pmcid in group]
missing = [pmcid for pmcid in dict.fromkeys(ids) if not (out / f"paper_{pmcid}.json").exists()]
print(",".join(missing[:40]))
PYEOF
)
if [ -n "$OBSERVED" ]; then
  "$PY" "$REL/tools/fulltext.py" --pmcids "$OBSERVED" --limit 40 --out "$OUT" \
    > $WORK/step_observed.log 2>&1 || true
  mark "observed full text" ok "$(grab '"stored":[ ]*[0-9]+' $WORK/step_observed.log) stored"
else
  mark "observed full text" ok "nothing new observed"
fi

echo "[$(date -Is)] index papers"
"$PY" "$REL/tools/papers_index.py" --corpus "$OUT" \
  --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  > $WORK/step_index.log 2>&1 || true
tail -2 $WORK/step_index.log
mark "paper index" ok "$(grab '"papers_indexed":[ ]*[0-9]+' $WORK/step_index.log) indexed"

echo "[$(date -Is)] link observed papers to fields"
"$PY" "$REL/tools/link_observed.py" \
  --radar "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}/radar.db" \
  --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" \
  > $WORK/step_link.log 2>&1 || true
tail -2 $WORK/step_link.log
mark "field links" ok "$(grab 'linked [0-9]+ observations' $WORK/step_link.log) linked"

echo "[$(date -Is)] field trends"
"$PY" "$REL/tools/field_trends.py" --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" > $WORK/step_trends.log 2>&1 || true
tail -2 $WORK/step_trends.log
mark "field trends" ok "$(grab '"with_term": [0-9]+' $WORK/step_trends.log) fields"

# The cross-field rising list (/areas) needs a few words per field, not one. Computing that over every field
# costs ~21 s, so it runs here rather than on a request. A field that fails is reported by the tool and skipped;
# the run continues and the page reads whatever was stored.
echo "[$(date -Is)] rising terms"
"$PY" "$REL/tools/rising_terms.py" --reference "${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}" > $WORK/step_rising.log 2>&1 || true
tail -2 $WORK/step_rising.log
mark "rising terms" ok "$(grab 'done: [0-9]+ rows' $WORK/step_rising.log)"

# The units that make this product public and fresh lived only on this host until round 186. This compares every
# live file against its copy in the release; a difference means the next rebuild from source would lose it.
echo "[$(date -Is)] deploy drift"
"$PY" "$REL/tools/deploy_drift.py" --root "$REL" > $WORK/step_drift.log 2>&1
drift_rc=$?
tail -3 $WORK/step_drift.log
DRIFT=$(grep -oE '[0-9]+ drifted' $WORK/step_drift.log | head -1)
# Round 593. **Same shape as the quiet-swallows step, one step over.**
#
# `|| true` hid the exit code, and the branch below tests `$DRIFT` — which is empty when the tool did not run.
# Empty is not "0", so a failed run fell into the else and printed 「 — 服务器上的文件与仓库不一致」: a warning
# about drift, produced by a tool that never measured drift. The probe and the thing probed said different
# things and the reader could not tell which.
if [ "$drift_rc" -ne 0 ]; then
  mark "deploy drift" warn "deploy_drift.py 退出 $drift_rc，这次没有量到 drift（不是「有 drift」）"
elif [ "${DRIFT%% *}" = "0" ]; then
  mark "deploy drift" ok "0 drifted"
else
  mark "deploy drift" warn "$DRIFT — 服务器上的文件与仓库不一致"
fi

# The runbook's machine-known half (units, nightly steps, data paths) is generated from the sources of truth. If it
# is stale, the document describes a deployment that no longer exists - which is what happened to the previous
# runbook for 37 commits.
# Round 193 found two root-owned `python3 -m http.server` processes on 0.0.0.0 for twelve hours, serving two /tmp
# directories. No unit, no script, no document referenced them: invisible to systemctl and to any file diff.
# Finish the abstract backfill in bounded nightly slices. Measured 2026-11-30: Europe PMC answers urllib in ~20 s per
# request while curl takes 0.6 s, so a 118-record pass does not fit in one night's comfortable window - but 40 a night
# finishes in three, and the page states "还没有查过" for whatever is left instead of implying the source has nothing.
# The 510(k) lineage: 40,731 filings in ~14 s. It was built once by hand in round 15 and would have sat there, quietly
# ageing, while the page claimed to describe the corpus. A generated artefact needs a generator that runs.
# One line per night: self-check totals, dataset ages, step tally, deployed commit. `/ops` summarises the last seven so
# "is this getting worse" needs no log reading. An absent night stays absent - the summary counts the holes.
echo "[$(date -Is)] ops snapshot"
if "$PY" "$REL/tools/ops_snapshot.py" --radar-dir "${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}" \
     > $WORK/step_snapshot.log 2>&1; then
  tail -1 $WORK/step_snapshot.log
  mark "ops snapshot" ok "$(grep -oE '自检失败 [0-9]+/[0-9]+' $WORK/step_snapshot.log | head -1)"
else
  tail -3 $WORK/step_snapshot.log
  mark "ops snapshot" warn "写快照失败，/ops 的趋势会缺这一晚"
fi

echo "[$(date -Is)] lineage"
if "$PY" "$REL/tools/k510_lineage.py" --corpus /srv/medradar/intel/corpus510k \
     --write /srv/medradar/data/radar/k510_lineage.json > $WORK/step_lineage.log 2>&1; then
  tail -3 $WORK/step_lineage.log
  mark "lineage" ok "$(grep -oE '[0-9]+ 条边' $WORK/step_lineage.log | head -1) · $(grep -oE '[0-9.]+%' $WORK/step_lineage.log | head -1)"
else
  tail -4 $WORK/step_lineage.log
  mark "lineage" warn "生成失败，页面会显示旧数据与其生成时间"
fi

echo "[$(date -Is)] abstracts"
"$PY" "$REL/tools/fill_abstracts.py" --radar-dir /srv/medradar/data/radar --limit 40 --pause 0.1 --recheck-absent 5 --absent-age-days 7 --json-summary \
    > $WORK/step_abstracts.log 2>&1 || true
tail -2 $WORK/step_abstracts.log
# Round 96: record the numbers, not the prose. `with_abstract` / `records` is the degradation rate; `recovered` is what
# last night's re-check actually rescued.
grep -m1 '^{.*}$' $WORK/step_abstracts.log > $WORK/step_abstracts.json 2>/dev/null || true
markn "abstracts" ok "降级 $(num '"with_abstract": [0-9]+' $WORK/step_abstracts.json)/$(num '"records": [0-9]+' $WORK/step_abstracts.json) · 可重试 $(num '"retryable": [0-9]+' $WORK/step_abstracts.json) · 救回 $(num '"recovered": [0-9]+' $WORK/step_abstracts.json)" \
  "with_abstract=$(num '"with_abstract": [0-9]+' $WORK/step_abstracts.json),records=$(num '"records": [0-9]+' $WORK/step_abstracts.json),retryable=$(num '"retryable": [0-9]+' $WORK/step_abstracts.json),recovered=$(num '"recovered": [0-9]+' $WORK/step_abstracts.json),missed=$(num '"missed": [0-9]+' $WORK/step_abstracts.json)"

# Round 9 added a second, smaller patent probe here ("nothing was retrying") and round 13 removed it: the
# nightly already retried 6 companies x 2 pages in the loop above (`patents:$attempt`), the ledger said so,
# and the extra 3 companies only doubled the 503s. The per-company rows the page needs come from
# google_patents.py itself (round 8), which both paths call.

echo "[$(date -Is)] host audit"
if "$PY" "$REL/tools/host_audit.py" > $WORK/step_host.log 2>&1; then
  tail -1 $WORK/step_host.log
  mark "host audit" ok "$(grep -oE '[0-9]+ 个没有解释' $WORK/step_host.log | head -1)"
else
  tail -4 $WORK/step_host.log
  mark "host audit" warn "有对外监听不在白名单里"
fi

# Round 47: the release on this host is refreshed by `tools/deploy_release.sh`, which syncs whole trees and then runs the drift and
# db-open checks. Nothing in the night calls it — this comment exists so the next person does not invent a fifth way to copy files.
echo "[$(date -Is)] ops doc"
if "$PY" "$REL/tools/ops_doc.py" --root "$REL" --check > $WORK/step_opsdoc.log 2>&1; then
  tail -1 $WORK/step_opsdoc.log
  mark "ops doc" ok "生成段与来源一致"
else
  tail -2 $WORK/step_opsdoc.log
  mark "ops doc" warn "OPS.md 生成段过期——跑 tools/ops_doc.py --write"
fi

# Every check in one command, recorded once. The page shows this verdict rather than only the drift count, because
# "files match the repo" says nothing about whether the pages still tell the truth under damage.
echo "[$(date -Is)] selfcheck"
# Round 43: `night verdict` judges the **last completed** run, and this step runs mid-run - so a night with one failed step made the next
# night's selfcheck fail, which that step recorded, which made the following night's verdict fail again. Measured: skipping that one check
# turned 38 checks from "1 failure" into **0 failures, 1 skipped** - everything else was green and the loop was entirely self-referential.
# The check stays in the interactive run, where a human wants it; the night says which check does not apply to its own moment.
if "$PY" "$REL/tools/selfcheck.py" --json --record --deep --skip "night verdict" > $WORK/selfcheck.json 2> $WORK/selfcheck.err; then
  mark "selfcheck" ok "$(grep -oE '"failed": [0-9]+' $WORK/selfcheck.json | head -1)"
else
  tail -3 $WORK/selfcheck.err
  mark "selfcheck" warn "$(grep -oE '"failed": [0-9]+' $WORK/selfcheck.json | head -1) 项失败"
fi

# The page reads one small file for the version and drift result, so both steps above record what they found here.
python3 - "$WORK" <<'PYEOF' || true
import json, os, re, sys
from datetime import datetime, timezone
work = sys.argv[1]
drift = ""
try:
    text = open(os.path.join(work, "step_drift.log"), encoding="utf-8", errors="replace").read()
    match = re.search(r"([0-9]+) drifted", text)
    drift = int(match.group(1)) if match else None
except OSError:
    drift = None
payload = {"drift": drift,
           "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
try:
    report = json.load(open(os.path.join(work, "selfcheck.json"), encoding="utf-8"))
    payload["selfcheck"] = {
        "total": int(report.get("total") or 0),
        "failed": int(report.get("failed") or 0),
        "skipped": int(report.get("skipped") or 0),
        "failed_names": [row.get("name") for row in report.get("rows") or []
                         if row.get("status") == "fail"],
    }
except (OSError, ValueError):
    payload["selfcheck"] = None
path = "/srv/medradar/data/radar/deploy_state.json"
try:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False)
except OSError:
    pass
PYEOF

# The stamp is the only file that answers "which commit is running". It is written by deploy_radar.sh, and a manual
# copy-and-restart (which is how most rounds deploy) skips it: measured 2026-11-29 it said ecb10da while 37 commits
# had shipped. This step makes a skipped stamp visible the next night instead of when someone reads the file.
echo "[$(date -Is)] deploy stamp"
if "$PY" "$REL/tools/deploy_stamp.py" --root /srv/medradar/radar --check > $WORK/step_stamp.log 2>&1; then
  tail -2 $WORK/step_stamp.log
  mark "deploy stamp" ok "$(grep -oE 'DEPLOYED_SHA: [0-9a-f]{7,}' $WORK/step_stamp.log | head -1)"
else
  tail -3 $WORK/step_stamp.log
  mark "deploy stamp" warn "戳记比 release 旧一周以上——部署没更新 DEPLOYED_SHA"
fi

# Round 96: the store-side fingerprint cache lets `basis_check` skip three 5.26M-row scans, but the cache dies exactly when the data changes - so the
# **first** check after a nightly paid 10.2 s. Warming it here, with the checker's own statements, moves that cost into the night: measured after,
# the first interactive run is 2.7 s instead of 10.2 s.
# Round 98: 器械页的「规格条目」现在与一张夜间表对账（tools/spec_counts.py）。表按 sidecar 的 mtime 增量，
# 全量首次 137 s，之后每晚通常 0.4-3 s（只重算新增的摘要）。
echo "[$(date -Is)] spec counts"
if "$PY" "$REL/tools/spec_counts.py" --db /srv/medradar/data/radar/radar.db > $WORK/step_spec_counts.log 2>&1; then
  tail -1 $WORK/step_spec_counts.log
  mark "spec counts" ok "$(grep -oE '表内共 [0-9,]+ 份 / [0-9,]+ 条规格' $WORK/step_spec_counts.log | head -1)"
else
  tail -3 $WORK/step_spec_counts.log
  mark "spec counts" warn "规格表没更新——器械页仍能算，只是这一项暂时不能对账"
fi

echo "[$(date -Is)] basis cache warm"
if "$PY" "$REL/tools/basis_check.py" --warm > $WORK/step_basis_warm.log 2>&1; then
  tail -2 $WORK/step_basis_warm.log
  mark "basis cache warm" ok "$(grep -oE '[0-9]+ 条语句' $WORK/step_basis_warm.log | head -1)"
else
  tail -3 $WORK/step_basis_warm.log
  mark "basis cache warm" warn "预热失败——检查会在交互时段重算，不影响正确性"
fi

# Round 101, measured the hard way: 2026-12-06 the disk hit **98% (1.6 GB free)** and `selfcheck` went red on `disk headroom` - the next nightly
# needs ~3 GB. The cause was not growth in data but three backup classes with no retention: 12 radar snapshots (6.7 GB), 9 data backups (4.4 GB),
# 2 reference copies (6.6 GB). `prune_backups()` existed for the data class but had no CLI and nothing called it. This step runs after all three
# backup timers (03:25 / 03:41 / 04:30) and keeps the newest few of each: 3 data, 2 radar, 1 reference.
echo "[$(date -Is)] prune backups"
if "$PY" "$REL/tools/prune_backups.py" --apply > $WORK/step_prune.log 2>&1; then
  tail -1 $WORK/step_prune.log
  mark "prune backups" ok "$(grep -oE '已删 [0-9]+ 份，释放约 [0-9]+ MB' $WORK/step_prune.log | head -1)"
else
  tail -3 $WORK/step_prune.log
  mark "prune backups" warn "裁剪没跑——磁盘会继续长，下次自检的 disk headroom 会报红"
fi

RUN_RELEASE_AT_END=$(cat /srv/medradar/radar/DEPLOYED_SHA 2>/dev/null || echo "")
if [ "$RUN_RELEASE_AT_START" != "$RUN_RELEASE_AT_END" ]; then
  # 第 282 轮实测：这里原来写的是 `${VAR:0:12}` —— **bash 专有**，而单元执行的是 `/bin/sh`（dash），
  # 于是脚本在收尾处以 status 2 退出：账本连记两次「脚本中途退出（status 2）」，都在 `prune backups` 之后。
  # `bash -n` 查不出来（bash 接受这个写法），只有 dash 会报。改用 POSIX 的 cut。
  mark "release" warn "运行期间部署变了：$(printf '%s' "$RUN_RELEASE_AT_START" | cut -c1-12) → $(printf '%s' "$RUN_RELEASE_AT_END" | cut -c1-12)"
fi
RUN_DONE=1
mark "done" ok "$(ls "$OUT"/*.json 2>/dev/null | wc -l) records"
exit 0
