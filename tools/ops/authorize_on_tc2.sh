#!/bin/bash
# 在 tc2 上授权 tc 的备份钥匙（限定来源 IP），并把备份目录准备好
set -e
PUB=/tmp/tc2_backup.pub
[ -f "$PUB" ] || { echo "missing $PUB"; exit 1; }
LINE="restrict,from=\"170.106.142.49\" $(cat "$PUB")"
mkdir -p ~/.ssh
touch ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
# 按公钥主体（第三列）判重，避免重复追加
BODY=$(awk '{print $2}' "$PUB")
if grep -qF "$BODY" ~/.ssh/authorized_keys; then
  echo "already_authorized"
else
  printf '%s\n' "$LINE" >> ~/.ssh/authorized_keys
  echo "authorized"
fi
mkdir -p /srv/offsite/medradar/reference /srv/offsite/medradar/radar
echo "dirs_ready"
df -h / | tail -1
