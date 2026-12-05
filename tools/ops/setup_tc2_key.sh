#!/bin/bash
# 在 tc 上准备到 tc2 的备份专用钥匙（只生成、不加授权；授权由另一边做）
set -e
KEY=/root/.ssh/tc2_backup_ed25519
if [ ! -f "$KEY" ]; then
  ssh-keygen -t ed25519 -N "" -C "tc-to-tc2-backup" -f "$KEY" >/dev/null
  echo "generated"
else
  echo "exists"
fi
cp "$KEY.pub" /tmp/tc2_backup.pub
echo "pubkey_bytes=$(wc -c < /tmp/tc2_backup.pub)"
