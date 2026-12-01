#!/bin/sh
# Patent window probe - adaptive.
#
# Round 161 measured the door: open at 02:52 (200), closed by 02:57 (500, then 503). Round 163 makes the probe act on its own last
# result instead of taking the same slice every time:
#
#   previous attempt found the door open  → take a bigger slice (2 companies, 8 pages, up to 20 requests)
#   previous attempt found it shut        → stay cheap (1 company, 3 pages, up to 6 requests)
#
# Both modes stop at the first refusal, so a window that slams shut costs one request. Every attempt is recorded with its mode, which is
# what lets the page say how much of the gain came from small probes and how much from seized windows.
set -u
REL=/srv/medradar/radar/releases/intel-v4-202611231850
PY=/srv/medradar/radar-venv/bin/python
OUT=/srv/medradar/data/radar/patent_window.jsonl
WORK=$(mktemp -d "${TMPDIR:-/tmp}/medradar-window.XXXXXX") || WORK=/tmp
trap 'rm -rf "$WORK"' EXIT

# The previous row decides the slice. No history, or an unreadable last row, means "stay cheap".
#
# Round 163: the first version matched the row with shell globs that assumed a space after the colon, so the row this very script
# writes (`"rows":3`) matched neither pattern and the adaptive slice never engaged. Reading the two fields the same way the rest of the
# script does removes the assumption about spacing.
LAST_OPEN=0
if [ -f "$OUT" ]; then
  LAST=$(tail -1 "$OUT" 2>/dev/null)
  LAST_ROWS=$(printf '%s' "$LAST" | grep -oE '"rows": ?[0-9]+' | tr -dc '0-9')
  LAST_NET=$(printf '%s' "$LAST" | grep -oE '"net": ?[0-9]+' | tr -dc '0-9')
  if [ "${LAST_ROWS:-0}" -gt 0 ] || [ "${LAST_NET:-0}" -gt 0 ]; then
    LAST_OPEN=1
  fi
fi

if [ "$LAST_OPEN" -eq 1 ]; then
  MODE=seize; COMPANIES=2; PAGES=8; MAXREQ=20
else
  MODE=probe; COMPANIES=1; PAGES=3; MAXREQ=6
fi

"$PY" "$REL/tools/google_patents.py" --top-companies "$COMPANIES" --pages "$PAGES" --max-requests "$MAXREQ" \
  --budget-report --skip-covered --stop-after-failures 1 > "$WORK/out.log" 2>&1
STATUS=$?
REQUESTS=$(grep -oE '"requests": [0-9]+' "$WORK/out.log" | head -1 | tr -dc '0-9')
BLOCKED=$(grep -oE '"blocked": [0-9]+' "$WORK/out.log" | head -1 | tr -dc '0-9')
NET=$(grep -oE '"net_applicant_rows": [0-9]+' "$WORK/out.log" | head -1 | tr -dc '0-9')
ROWS=$(grep -oE '"rows_written": [0-9]+' "$WORK/out.log" | head -1 | tr -dc '0-9')
STOPPED=0
grep -q 'stopping after' "$WORK/out.log" 2>/dev/null && STOPPED=1
printf '{"at":"%s","status":%s,"mode":"%s","requests":%s,"blocked":%s,"rows":%s,"net":%s,"stopped":%s}\n' \
  "$(date -Is)" "${STATUS:-0}" "$MODE" "${REQUESTS:-0}" "${BLOCKED:-0}" "${ROWS:-0}" "${NET:-0}" "$STOPPED" >> "$OUT"

if [ "$(wc -l < "$OUT")" -gt 4000 ]; then
  tail -4000 "$OUT" > "$OUT.tmp" && mv "$OUT.tmp" "$OUT"
fi
exit 0
