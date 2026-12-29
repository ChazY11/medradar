#!/bin/sh
# Event discovery, every two hours.
#
# Why this exists (round 124): the four event scanners were real and the store was idempotent, but **nothing ran them**. Discovery latency was
# therefore "however long until an operator typed the command" - measured over ten rounds, the live-event sample was **1**. A radar that only
# sweeps when someone asks is not a radar.
#
# Windows are deliberately small (3 days). The store is idempotent and `first_detected_at` never moves forward, so an overlapping window costs
# one HTTP round trip per source and cannot double-count. Small windows are what makes a two-hour cadence affordable.
#
# Every run appends one row per source to ${RADAR}/events_scan.jsonl:
#     {"at": "...", "source": "sec_edgar", "ok": true, "stored": 3, "updated": 0, "note": "..."}
# `tools/ops/events_status.py` reads that file, so "when did we last look" is answerable without reading logs.
#
# Exit status is 0 unless every single source failed. A blocked source is a normal two hours (MassDevice answered 403 for weeks); the row says
# so, and the next window tries again.
set -u
# 指向**稳定指针**而不是某次发布的目录名：`app-intel` 是 deploy_release.sh 维护的软链，
# 写死 intel-v4-2026… 的版本名会在下一次发布后指向一个存在但不更新的旧树。
REL=${MEDRADAR_RELEASE:-/srv/medradar/radar/releases/app-intel}
PY=${MEDRADAR_PYTHON:-/srv/medradar/radar-venv/bin/python}
RADAR=${MEDRADAR_RADAR_DIR:-/srv/medradar/data/radar}
DB="$RADAR/radar.db"
OUT="$RADAR/events_scan.jsonl"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/medradar-events.XXXXXX") || WORK=/tmp
trap 'rm -rf "$WORK"' EXIT

# One lock, so a manual run and the timer cannot both write.
LOCK="$RADAR/events_scan.lock"
if [ -f "$LOCK" ]; then
  HELD=$(cat "$LOCK" 2>/dev/null || echo "")
  if [ -n "$HELD" ] && kill -0 "$HELD" 2>/dev/null; then
    echo "[$(date -Is)] another event scan (pid $HELD) is running - skipping"
    exit 0
  fi
  rm -f "$LOCK"
fi
( set -C; echo "$$" > "$LOCK" ) 2>/dev/null || { echo "[$(date -Is)] lost the race for $LOCK"; exit 0; }

RUN_AT=$(date -Is)
FAILED=0
TOTAL=0
# 被节奏闸门跳过的源数（第 202 轮）。不计入 TOTAL，但**必须出现在汇总行里**——
# 否则一个被永久跳过的源在 "9/9 ok" 里等于不存在，而那正是「静默少采」。
SKIPPED=0

# Sum every `<label> N` occurrence in a log. A run can report one per sub-source, and taking only the first under-counts.
sum_of() {
  grep -oE "$1[[:space:]]*[0-9]+" "$2" 2>/dev/null | grep -oE '[0-9]+$' | awk '{s+=$1} END {print s+0}'
}

record() {
  # record SOURCE OK STORED UPDATED NOTE
  "$PY" - "$OUT" "$RUN_AT" "$@" <<'PYEOF' 2>/dev/null || true
import json, sys
path, at, source, ok, found, stored, updated, note = sys.argv[1:9]
with open(path, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"at": at, "source": source, "ok": ok == "1",
                             "found": int(found or 0), "stored": int(stored or 0),
                             "updated": int(updated or 0), "note": note}, ensure_ascii=False) + "\n")
PYEOF
}

# 节奏闸门（第 201 轮）：配置里写了的源按「每 N 轮一次」跑，没写的每轮都跑。
#
# 为什么放在壳里而不是各个扫描器内部：**链是唯一决定 "这一轮跑什么" 的地方**。放在各扫描器里，
# 12 个车道要各自实现一遍，而且没有任何一张表能回答"这一轮跳过了谁"。
# 判定本身仍然只有一份实现（tools/ops/source_cadence.py → medradar/.../cadence.py）。
#
# 退出码 0 = 跑，3 = 跳过；其它码照旧视为失败（不要把它当成"跳过"吞掉）。
# 降频只适用于常规发现；若库内存在确定性可重建的存量修复债（例如专利授权日
# 已知但证据日期为空、NIH 项目号可派生但 stored canonical 为空），本轮强制跑，
# 修清后自动恢复节奏。探针只读数据库，失败也照跑，不能把治理故障变成少采。
cadence_gate() {
  name=$1
  # 账本按**步骤名**统计（step 的第一个参数），闸门按**配置名**判断（cadence.toml 的键）。
  # 两者可以不同：`news_mdo` 的步骤叫 `news`，`uspto_patents` 的步骤叫 `patents`。
  # 第 272 轮实测：跳过记录写成闸门名，于是 events_status 里 `news`/`patents` 仍然「停摆」。
  label=${2:-$1}
  "$PY" "$REL/tools/ops/source_cadence.py" --gate "$name" \
      --config "$REL/deploy/intel/cadence.toml" --store "$DB" --repair-debt >> "$WORK/cadence.log" 2>&1
  code=$?
  note=$(tail -1 "$WORK/cadence.log" 2>/dev/null || echo "")
  case "$code" in
    0)
      case "$note" in
        *repair-debt*) echo "[$(date -Is)] cadence repair-debt override: $name · $note" ;;
      esac
      return 0 ;;
    3)
      SKIPPED=$((SKIPPED + 1))
      echo "[$(date -Is)] cadence skip: $name · $note"
      # 第 272 轮实测：跳过时**不写账本**，于是 events_status 看到这个源的「最后一次 ok」越来越旧，
      # 把「按计划跳过」报成「停摆/从没成功过」——两条完全不同的状态共用一个标签。
      # 跳过是**调度器正常工作**，要留痕：ok=true + 备注写明 skipped by cadence。
      # 这样只有真停摆（整条链没跑、账本一行都不增）才会继续报警。
      record "$label" 1 0 0 0 "skipped by cadence: $note"
      return 3 ;;
    *) echo "[$(date -Is)] cadence gate failed: $name (exit $code)"; return 0 ;;  # 闸门自身坏了就照跑，不能因治理而丢数据
  esac
}

step() {
  label=$1; shift
  echo "[$(date -Is)] $label"
  "$@" > "$WORK/$label.log" 2>&1
  status=$?
  tail -3 "$WORK/$label.log"
  stored=$(sum_of '新增' "$WORK/$label.log")
  updated=$(sum_of '更新' "$WORK/$label.log")
  found=$(grep -oE '合计 [0-9]+ 命中' "$WORK/$label.log" | grep -oE '[0-9]+' | head -1 || echo 0)
  [ "${found:-0}" -gt 0 ] || found=$(grep -oE '去重后 ([0-9]+) 条' "$WORK/$label.log" | grep -oE '[0-9]+' | head -1 || echo 0)
  warn=$(grep -E '^[[:space:]]+!' "$WORK/$label.log" | head -1 | sed 's/^ *! *//' | cut -c1-60)
  note="found=${found:-0} new=${stored} upd=${updated}"
  [ -n "$warn" ] && note="$note · $warn"
  [ "$status" -eq 0 ] || FAILED=$((FAILED + 1))
  TOTAL=$((TOTAL + 1))
  record "$label" "$([ "$status" -eq 0 ] && echo 1 || echo 0)" "${found:-0}" "$stored" "$updated" "$note"
  return 0
}

cd "$REL" || exit 1

# 第 312 轮：固定 `--since 3 days ago` 是滑动窗口，漏跑一次就永久丢申报。
# 改用按公司水位（第一次回看 30 天，之后从上次见过的申报日续），失败不推进水位。
step sec_edgar "$PY" tools/ops/scan_commercial_events.py --watchlist --limit 8 \
  --watermarks /srv/medradar/data/radar/sec_watermarks.json --store "$DB"
step hkex_news "$PY" tools/ops/scan_hkex.py --days 3 --store "$DB"
# Round 174: A 网络此前只有 SEC（美国）与披露易（香港）。巨潮是第一条中国 A 股来源——
# 中国械企在 510(k) 里频繁出现，而它们在自家交易所公告了什么，我们此前完全看不到。
step cninfo "$PY" tools/ops/scan_cninfo.py --days 14 --limit 30 --store "$DB"
# 第 205 轮实测：openFDA 的数据集**上游滞后约 40 天**（`sort=date_received:desc` 返回的最新记录是
# 2026-10-30，而当天是 2026-12-09）。所以 3 天窗口里**永远没有数据**——四个 openfda 子源因此在
# 判定上「有产出但事件全旧」，被新鲜度规则降为 DEGRADED。
# 用 60 天窗口重跑同一天：maude +35、510k +229、pma +164、recall +96（18 秒，store 幂等不会重复计数）。
# 窗口放宽的代价是「多一次翻页」，收益是不再漏掉上游滞后的那一段。
step openfda "$PY" tools/ops/scan_regulatory.py --days 60 --store "$DB"
# Round 127: `openfda` is one ledger row covering three sub-sources, so its cadence hid which of them was late.
# The scanner already prints one line per sub-source; record those as their own rows so the latency report can name the slow one.
split_openfda() {
  at=$(date -Is)
  # Round 165: `openfda_pma` 加入分项记账——它此前有 999 条观测、0 条事件（PMA 决定没被抽成事件），
  # 现在它产出的每一次批准都要能被单独看见，否则"PMA 有没有新批"这个问题的答案还是靠猜。
  for sub in openfda_510k openfda_recall openfda_maude openfda_pma; do
    line=$(grep -E "^ *$sub " "$WORK/openfda.log" 2>/dev/null | head -1)
    [ -n "$line" ] || continue
    new=$(echo "$line" | grep -oE '新增 [0-9]+' | grep -oE '[0-9]+' || echo 0)
    upd=$(echo "$line" | grep -oE '更新 [0-9]+' | grep -oE '[0-9]+' || echo 0)
    "$PY" - "$OUT" "$at" "$sub" "$new" "$upd" <<'PYEOF' 2>/dev/null || true
import json, sys
path, at, source, stored, updated = sys.argv[1:6]
with open(path, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"at": at, "source": source, "ok": True,
                             "found": int(stored) + int(updated), "stored": int(stored),
                             "updated": int(updated), "note": f"sub-source of openfda: new={stored} upd={updated}"},
                            ensure_ascii=False) + "\n")
PYEOF
  done
}
split_openfda

# Round 170: C 网络此前全部是美国 FDA。MHRA 是第一条非美国监管来源，且给的是真实发布时间。
step mhra "$PY" tools/ops/scan_mhra.py --days 14 --limit 50 --store "$DB"
# 2026-12-17: Health Canada has had a scanner and source_state update since round 171, but the
# chain never called it - source_state stayed at 2026-12-08 (203 h) and the health probe
# reported it stale. Wire it into the same two-hour cadence; the 16 MB open-data file is
# cached for 6 h by the scanner, so most runs only re-read the local cache.
step health_canada "$PY" tools/ops/scan_health_canada.py --store "$DB" --days 180
# Dedicated device notices. A failed publisher has its own failed step and cannot
# stop its neighbours. The MHRA search above misses the individual weekly references.
step bfarm_fsn "$PY" -m medradar.intelligence.events.scan_notices bfarm_fsn --store "$DB"
step mhra_fsn "$PY" -m medradar.intelligence.events.scan_notices mhra_fsn --store "$DB"
step fda_device_alerts "$PY" -m medradar.intelligence.events.scan_notices fda_device_alerts --store "$DB"
# ANSM category 94 is a sparse first-party archive (47 device/IVD decisions over 2017-2026,
# measured 2026-12-29): use a long window, otherwise the default 21 days would always be empty.
step ansm_alerts "$PY" -m medradar.intelligence.events.scan_notices ansm_alerts --days 3650 --store "$DB"
# MedWatch RSS: only device safety communications + provider letters are unique; its early
# alerts are already covered by fda_device_alerts (15/20 overlap measured 2026-12-29).
step medwatch_alerts "$PY" -m medradar.intelligence.events.scan_notices medwatch_alerts --days 60 --store "$DB"
# Round 170/171: C 网络此前全部是美国 FDA。MHRA 是第一条非美国监管来源，且给的是真实发布时间。
# Round 176: B 网络此前只有三个各自写死的抓取器（合计 13 条事件）。行业媒体 RSS 带真实 pubDate，
# 这一路能算延迟。GDELT 对本出口 IP 持续 429（限流按 IP），MassDevice/Fierce 403/522——都不用。
step rss_media "$PY" tools/ops/scan_rss_media.py --limit 30 --store "$DB"
cadence_gate news_mdo news && step news "$PY" tools/ops/scan_news_leads.py --store "$DB"
# Round 128: D 网络（科研）此前"有数据无事件"。NIH 资助记录在观测表里本来就采着，这一步把它变成事件——
# 谁拿到钱、做什么器械方向。窗口不做日期过滤：观测表里最新的一批就是新的，重复的由事件 id 幂等吃掉。
# 2026-12-30: `--limit 400` was a fixed top-N of raw observations before the
# device-title filter. Production had 5,418 observations; top400 yielded only
#106 eligible projects while the full set yielded1,086. Of the186 distinct
# projects already present in events,80 were outside top400. The scheduled
# lane must scan every observation; an explicit --limit remains available.
cadence_gate nih_grants && step nih_grants "$PY" tools/ops/scan_research.py --db "$DB" --store "$DB"
# Round 161: F 网络（产业活动）此前只有一个能手工跑通的采集器，**没有任何东西定时跑它**——第 159 轮回填了 181 条，
# 然后数据就停在那里。一个只在你手动输入命令时才更新的源，不是雷达。这里接进同一个两小时节拍：
# 先采集 USAspending（30 天窗口，1 页，够便宜），再把它变成观测与事件。
# 采集器必须拿到 MEDRADAR_HOME，否则它会往只读的发布目录里写 data/ 并失败（实测 PermissionError）。
procurement_lane() {
  MEDRADAR_HOME="${MEDRADAR_HOME:-$RADAR}" "$PY" -m medradar.intelligence.pipeline collect \
    --source procurement --start-date "$(date -d '30 days ago' +%Y-%m-%d)" --max-pages 1
  MEDRADAR_HOME="${MEDRADAR_HOME:-$RADAR}" "$PY" tools/ops/scan_procurement.py \
    --intel-db "${MEDRADAR_HOME:-$RADAR}/data/medradar.sqlite" --store "$DB"
}
# 2026-12-30: `--limit 300` was a contract-value top-N window, not a complete
# scan. medradar.sqlite held 1,218 eligible awards and radar.db held 328
# procurement events; the newest write fix repaired the 300 inside the window,
# while all 28 outside it kept the stale snapshot evidence timestamp forever.
# The scheduled lane must cover every eligible award; --limit remains an
# explicit operator choice for a bounded sample.
step procurement procurement_lane
# Round 162: E 网络（知识产权）此前**没有任何来源**——参考库里有 990 件授权，没人把它们变成事件，
# 而增量的上游（Google Patents XHR）当下返回 503。这里先用已有数据兑现它，并且只认 `applicant`：
# `query_matched` 行是**我们的检索词**，不是权利人（实测 1,366 行，会把 Salix 的专利算到 Medtronic 头上）。
# 2026-12-30: `--limit 400` was a sliding top-N window, not a complete scan.
# The reference held 1,130 eligible applicant rows; radar.db held 413 events,
# and 35 older events were already outside the newest 400.  Those 35 kept a
# null evidence publication date even after the writer was corrected.  The
# scheduled lane must cover every eligible applicant row; an explicit --limit
# remains available for an operator who deliberately wants a bounded sample.
cadence_gate uspto_patents patents && step patents "$PY" tools/ops/scan_patents.py --store "$DB"

# Round 167: 公司的跨源索引——294 家公司有事件，只有 5 家跨 ≥2 个网络（Boston Scientific 横跨 A/B/C/E/F 共 21 条）。
step company_index "$PY" tools/ops/company_index.py --write

# Round 169（审计发现）：`discovery_phase` 会**陈旧**。第 160 轮让 `source_published_at` 可被修正之后，
# 已存事件的相位仍停在被修正之前的值——实测：重算前 live 87 条，重算后 **7 条**，
# 其中 nih_reporter 的 "live" 样本中位延迟 4,336 小时（181 天）。一个把半年前的事算成"实时发现"的指标，
# 比没有指标更坏。判据只有一处（`phase_of_hours`），所以每次扫描后按时间戳重算。
# 第 316 轮：schema 一变，最新备份就"恢复不出当前 schema"——实测 2026-12-12 的新表
# `fda_letter_fact` 让 `reference backup` 转了红，而备份定时器是**每周日**才跑一次，
# 于是这条红线最多挂 7 天。工具本来就写了 `--if-schema-changed`，只是没人调用它。
# 接在这里：跳过时只比对 schema（毫秒级），需要时才整库快照（~40 s / 3.7 GB）。
# 第 316 轮实测：`--keep` 默认 2，而每份快照 3.7 GB。两次保留 + 现库 3.8 GB +
# 夜间重建要的 ~3 GB，放不进这台 59 GB 的盘（实测删掉旧那份才把可用空间从 1.6 GB 拉回 5.1 GB）。
# 保留 1 份：恢复只需要"一份能恢复当前 schema 的"，两份只会挤掉重建空间。
step reference_backup "$PY" tools/backup_reference.py --if-schema-changed --keep 1 --json

step phases "$PY" -c "import sys; sys.path.insert(0, '.'); from medradar.intelligence.events.store import EventStore; s = EventStore('$DB'); n = s.recompute_phases(); s.close(); print(f'相位重算 {n} 行')"

# Round 172：目标函数是「公开披露到我们发现的延迟」。这个数此前靠人手工算，每次口径还可能不同
# （第 169 轮重算相位后 live 从 87 掉到 7）。现在每轮写一行进账本，才能看趋势、也才看得见"多少算不了"。
# Round 172：目标函数是「公开披露到我们发现的延迟」。这个数此前只在有人手工查的时候存在——无法看趋势，也无法发现它悄悄变坏
# （第 169 轮重算相位后 live 从 87 掉到 7）。这里每轮 --record 一行进账本。
# 直接调用、不用 step 包装：报告不是"源"，用 step 会多记一行 found=0 的空行（实测出现过两行 latency）。
echo "[$(date -Is)] latency"
"$PY" tools/ops/latency_report.py --db "$DB" --ledger "$OUT" --record > "$WORK/latency.log" 2>&1 || echo "    ! 延迟报告失败（不影响本轮扫描）"
grep -E "监控起点|中位|说不了" "$WORK/latency.log" 2>/dev/null | head -3

echo "[$(date -Is)] events done: $((TOTAL - FAILED))/$TOTAL sources ok · ${SKIPPED} skipped by cadence (${TOTAL} ran, ${SKIPPED} not due)"
[ "$FAILED" -lt "$TOTAL" ] || exit 1
exit 0
