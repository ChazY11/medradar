#!/usr/bin/env bash
# 装 medradar-events 定时器（每 2 小时扫四个事件源）。只读安装 + 一次真实运行验证。
set -euo pipefail
REL=${MEDRADAR_RELEASE:-/srv/medradar/radar/releases/intel-v4-202611231850}
INTEL=/srv/medradar/intel

echo "[1/5] 复制脚本到 /srv/medradar/intel"
install -o medradar -g medradar -m 0755 /tmp/scan_events.sh "$INTEL/scan_events.sh"

echo "[2/5] 装 unit"
install -o root -g root -m 0644 /tmp/medradar-events.service /etc/systemd/system/medradar-events.service
install -o root -g root -m 0644 /tmp/medradar-events.timer /etc/systemd/system/medradar-events.timer
systemctl daemon-reload

echo "[3/5] 先手动跑一次（真实发包）"
sudo -u medradar env \
  MEDRADAR_RELEASE="$REL" \
  MEDRADAR_PYTHON=/srv/medradar/radar-venv/bin/python \
  MEDRADAR_RADAR_DIR=/srv/medradar/data/radar \
  /bin/sh "$INTEL/scan_events.sh" 2>&1 | tail -18

echo "[4/5] 启用定时器"
systemctl enable --now medradar-events.timer
systemctl list-timers medradar-events.timer --no-pager | head -3

echo "[5/5] 账本"
tail -4 /srv/medradar/data/radar/events_scan.jsonl 2>/dev/null || echo "  （还没有账本行）"
