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
# Round 133（硬化工期 5/30）：**抢不到 CPU 不等于死了。**
# 实测 2026-12-07：healthz 连续 6 分钟失败 → watchdog 重启 → SIGKILL 25 秒 → 读者看到 000；而重启后站点立刻回到
# 0.003–0.075 秒。原因是这台 2 vCPU 的机器上同时跑着 web（配额 150%）、intel pipeline、cloudflared 与健康检查，
# 一次重启修不好"CPU 被抢"，只会把正在服务的进程杀掉。所以：盒子忙的时候，失败**不计数**，并说清为什么。
MAX_LOAD="${MEDRADAR_WATCHDOG_MAX_LOAD:-3.0}"
LOAD1=$(awk '{print $1}' /proc/loadavg 2>/dev/null || echo 0)
if awk -v l="$LOAD1" -v m="$MAX_LOAD" 'BEGIN{exit !(l > m)}'; then
  logger -t medradar-watchdog "healthz failed but load1 ${LOAD1} > ${MAX_LOAD}: not counting (contention, not a wedge)"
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