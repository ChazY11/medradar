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

record() {
  # record SOURCE OK STORED UPDATED NOTE
  "$PY" - "$OUT" "$RUN_AT" "$@" <<'PYEOF' 2>/dev/null || true
import json, sys
path, at, source, ok, stored, updated, note = sys.argv[1:8]
with open(path, "a", encoding="utf-8") as handle:
    handle.write(json.dumps({"at": at, "source": source, "ok": ok == "1",
                             "stored": int(stored or 0), "updated": int(updated or 0),
                             "note": note}, ensure_ascii=False) + "\n")
PYEOF
}

step() {
  label=$1; shift
  echo "[$(date -Is)] $label"
  "$@" > "$WORK/$label.log" 2>&1
  status=$?
  tail -3 "$WORK/$label.log"
  stored=$(grep -oE '"?新增"?[: ]+[0-9]+' "$WORK/$label.log" | head -1 | grep -oE '[0-9]+$' || echo 0)
  updated=$(grep -oE '"?更新"?[: ]+[0-9]+' "$WORK/$label.log" | head -1 | grep -oE '[0-9]+$' || echo 0)
  note=$(grep -oE '命中[: ]+[0-9]+|去重(后)?[ ]*[0-9]+ 条|覆盖 [0-9]+/[0-9]+' "$WORK/$label.log" | head -2 | tr '\n' ' ')
  [ "$status" -eq 0 ] || FAILED=$((FAILED + 1))
  TOTAL=$((TOTAL + 1))
  record "$label" "$([ "$status" -eq 0 ] && echo 1 || echo 0)" "$stored" "$updated" "$note"
  return 0
}

cd "$REL" || exit 1

step sec_edgar "$PY" tools/ops/scan_commercial_events.py --watchlist --since "$(date -d '3 days ago' +%Y-%m-%d)" --limit 8 --store "$DB"
step hkex_news "$PY" tools/ops/scan_hkex.py --days 3 --store "$DB"
step openfda "$PY" tools/ops/scan_regulatory.py --days 3 --store "$DB"
step news "$PY" tools/ops/scan_news_leads.py --store "$DB"

echo "[$(date -Is)] events done: $((TOTAL - FAILED))/$TOTAL sources ok"
[ "$FAILED" -lt "$TOTAL" ] || exit 1
exit 0
