#!/bin/sh
# Round 199 (program M1): the service can accept connections and never answer - measured 2026-12-03, 30 s timeouts on every path while
# systemd still reported ctive (running). A process that is alive but wedged is invisible to Restart=always, so this watchdog asks a
# cheap endpoint and restarts after three consecutive failures.
# The URL and state file are overridable so the counter can be exercised against a dead port without touching the live service.
STATE="${MEDRADAR_WATCHDOG_STATE:-/run/medradar-watchdog.fails}"
LIMIT="${MEDRADAR_WATCHDOG_LIMIT:-3}"
URL="${MEDRADAR_WATCHDOG_URL:-http://127.0.0.1:8791/healthz}"
if curl -sf -o /dev/null --max-time 8 "$URL"; then
  echo 0 > "$STATE"
  exit 0
fi
n=$(( $(cat "$STATE" 2>/dev/null || echo 0) + 1 ))
echo "$n" > "$STATE"
logger -t medradar-watchdog "healthz failed $n/$LIMIT"
if [ "$n" -ge "$LIMIT" ]; then
  logger -t medradar-watchdog "restarting medradar-radar-web after $n failures"
  systemctl restart medradar-radar-web
  echo 0 > "$STATE"
fi