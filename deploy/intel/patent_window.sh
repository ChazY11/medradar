#!/bin/sh
# Patent window probe - adaptive, and greedy while the door is open.
#
# Measured 2026-12-02: the door answered 200 at 02:52 and, minutes later, 500 then 503 to the same requests. Nineteen probes after that
# found it shut; each spent three requests, so 62 requests bought nothing. Two changes from that measurement:
#
#   door shut (last row has no rows/net)  → one page, at most 2 requests: a closed door costs a second, not three requests
#   door open (last row has rows/net)     → seize: repeat slices until the source refuses or the slice cap is reached
#
# Both stop at the first refusal, so a window that slams shut costs one request. Every attempt records its mode and the number of slices
# taken, which is what lets the page say how much came from seized windows rather than from the nightly.
#
# Round 620. **This file existed only on the box.**
#
# `systemctl list-timers` showed `medradar-patent-window.timer` running every 15 minutes and `pages.py` read its
# output, but nothing under `deploy/` produced it. Rebuilding the host would have removed the probe silently —
# the only symptom being one fewer line in `list-timers`, which nobody reads.
#
# The second defect was in this file: `REL` named the release directory by full path
# (`releases/intel-v4-202611231850`), so the next deploy would have left this script calling
# `tools/google_patents.py` inside a release that no longer is `app`. It follows the symlink now.
set -u
REL=$(readlink -f /srv/medradar/radar/app)
PY=/srv/medradar/radar-venv/bin/python
OUT=/srv/medradar/data/radar/patent_window.jsonl
WORK=$(mktemp -d "${TMPDIR:-/tmp}/medradar-window.XXXXXX") || WORK=/tmp
trap 'rm -rf "$WORK"' EXIT

if [ ! -x "$PY" ] || [ ! -f "$REL/tools/google_patents.py" ]; then
  # Say it rather than record a probe that could not have happened. A row claiming 「0 requests」 because the
  # interpreter was missing is the same class of lie the cooldown branch below exists to prevent.
  echo "patent_window: REL=$REL or PY=$PY unusable; nothing probed" >&2
  exit 1
fi

# The previous row decides the mode. Read the two fields the same way the rest of this script reads them, so spacing in the JSON never
# matters - the first version matched with shell globs that assumed a space after the colon and never engaged.
LAST_OPEN=0
if [ -f "$OUT" ]; then
  LAST=$(tail -1 "$OUT" 2>/dev/null)
  LAST_ROWS=$(printf '%s' "$LAST" | grep -oE '"rows": ?[0-9]+' | tr -dc '0-9')
  LAST_NET=$(printf '%s' "$LAST" | grep -oE '"net": ?[0-9]+' | tr -dc '0-9')
  if [ "${LAST_ROWS:-0}" -gt 0 ] || [ "${LAST_NET:-0}" -gt 0 ]; then
    LAST_OPEN=1
  fi
fi

TOTAL_REQ=0
TOTAL_BLOCKED=0
TOTAL_ROWS=0
TOTAL_NET=0
SLICES=0
STOPPED=0
COOLDOWN=""

slice() {
  # $1 = companies, $2 = pages, $3 = max requests for this slice
  "$PY" "$REL/tools/google_patents.py" --top-companies "$1" --pages "$2" --max-requests "$3" \
    --budget-report --skip-covered --stop-after-failures 1 > "$WORK/slice.log" 2>&1
  STATUS=$?
  R=$(grep -oE '"requests": [0-9]+' "$WORK/slice.log" | head -1 | tr -dc '0-9')
  B=$(grep -oE '"blocked": [0-9]+' "$WORK/slice.log" | head -1 | tr -dc '0-9')
  N=$(grep -oE '"net_applicant_rows": [0-9]+' "$WORK/slice.log" | head -1 | tr -dc '0-9')
  W=$(grep -oE '"rows_written": [0-9]+' "$WORK/slice.log" | head -1 | tr -dc '0-9')
  TOTAL_REQ=$((TOTAL_REQ + ${R:-0}))
  TOTAL_BLOCKED=$((TOTAL_BLOCKED + ${B:-0}))
  TOTAL_ROWS=$((TOTAL_ROWS + ${W:-0}))
  TOTAL_NET=$((TOTAL_NET + ${N:-0}))
  if grep -q 'stopping after' "$WORK/slice.log" 2>/dev/null; then
    STOPPED=1
  fi
  # Round 187: measured on the box - 75 probes, 85 requests in total, and the last three sent **zero**. The tool was skipping every company
  # with 「skipped N companies in cooldown (soonest eligible 2026-12-02T19:05+00:00)」, so the ledger recorded "a probe" for nights when we
  # never knocked, and the page's 「门开 0 次」 counted those as evidence. A row that proves nothing must not look like a row that proves
  # something.
  if [ "${R:-0}" -eq 0 ] && grep -q 'in cooldown' "$WORK/slice.log" 2>/dev/null; then
    COOLDOWN=$(grep -oE 'soonest eligible [0-9T:+-]+' "$WORK/slice.log" | head -1 | sed 's/soonest eligible //')
  fi
  return "${STATUS:-0}"
}

if [ "$LAST_OPEN" -eq 1 ]; then
  MODE=seize
  # Up to four slices of 20 requests. The cap exists so one open window cannot spend the night's whole budget in a minute.
  while [ "$SLICES" -lt 4 ] && [ "$STOPPED" -eq 0 ]; do
    slice 2 8 20
    SLICES=$((SLICES + 1))
    [ "$STOPPED" -eq 1 ] && break
    [ "$TOTAL_ROWS" -eq 0 ] && break
  done
else
  MODE=probe
  # One company, one page: a shut door should cost one request, not three. Measured: 19 shut probes spent 62 requests and bought nothing.
  slice 1 1 2
  SLICES=1
fi

# A run that sent nothing because everyone is cooling down is not a probe: it is a schedule. It gets its own mode and the eligible time, so the
# page can say 「这一次没有敲门」 instead of counting it among the attempts.
if [ "$TOTAL_REQ" -eq 0 ] && [ -n "$COOLDOWN" ]; then
  MODE=cooldown
fi
printf '{"at":"%s","status":%s,"mode":"%s","slices":%s,"requests":%s,"blocked":%s,"rows":%s,"net":%s,"stopped":%s,"eligible":"%s"}\n' \
  "$(date -Is)" "${STATUS:-0}" "$MODE" "$SLICES" "$TOTAL_REQ" "$TOTAL_BLOCKED" "$TOTAL_ROWS" "$TOTAL_NET" "$STOPPED" "$COOLDOWN" >> "$OUT"

if [ "$(wc -l < "$OUT")" -gt 4000 ]; then
  tail -4000 "$OUT" > "$OUT.tmp" && mv "$OUT.tmp" "$OUT"
fi
exit 0
