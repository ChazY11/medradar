#!/bin/sh
# Patent window probe.
#
# Measured 2026-12-02: Google Patents answered 200 at 02:52 and, minutes later, returned 500 then 503 to the same requests. The nightly
# spends three attempts inside one thirty-minute window at a fixed hour, so it catches an open window only by luck - which is what
# twenty-one consecutive zero nights look like from the outside.
#
# This probe is deliberately cheap and frequent: one company, three pages, at most six requests, and it stops at the first refusal. When
# the window is shut it costs one request and a second; when it is open it takes a slice. Every attempt is recorded, open or shut, so the
# page can state how often the door is actually open instead of guessing.
set -u
REL=/srv/medradar/radar/releases/intel-v4-202611231850
PY=/srv/medradar/radar-venv/bin/python
OUT=/srv/medradar/data/radar/patent_window.jsonl
WORK=$(mktemp -d "${TMPDIR:-/tmp}/medradar-window.XXXXXX") || WORK=/tmp
trap 'rm -rf "$WORK"' EXIT

"$PY" "$REL/tools/google_patents.py" --top-companies 1 --pages 3 --max-requests 6 \
  --budget-report --skip-covered --stop-after-failures 1 > "$WORK/out.log" 2>&1
STATUS=$?
REQUESTS=$(grep -oE '"requests": [0-9]+' "$WORK/out.log" | head -1 | tr -dc '0-9')
BLOCKED=$(grep -oE '"blocked": [0-9]+' "$WORK/out.log" | head -1 | tr -dc '0-9')
NET=$(grep -oE '"net_applicant_rows": [0-9]+' "$WORK/out.log" | head -1 | tr -dc '0-9')
ROWS=$(grep -oE '"rows_written": [0-9]+' "$WORK/out.log" | head -1 | tr -dc '0-9')
[ -n "$(grep -c 'stopping after' "$WORK/out.log" 2>/dev/null)" ] && STOPPED=1 || STOPPED=0
printf '{"at":"%s","status":%s,"requests":%s,"blocked":%s,"rows":%s,"net":%s,"stopped":%s}\n' \
  "$(date -Is)" "${STATUS:-0}" "${REQUESTS:-0}" "${BLOCKED:-0}" "${ROWS:-0}" "${NET:-0}" "${STOPPED:-0}" >> "$OUT"

# Keep the file bounded: a quarter-hour timer writes 96 rows a day.
if [ "$(wc -l < "$OUT")" -gt 4000 ]; then
  tail -4000 "$OUT" > "$OUT.tmp" && mv "$OUT.tmp" "$OUT"
fi
exit 0
