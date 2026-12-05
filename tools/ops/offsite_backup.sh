#!/bin/bash
# 异地备份：把最新的参考库备份与最新的雷达库备份推到 tc2，并逐字节核对。
# 只在 tc 上跑；tc2 那边已经授权了 /root/.ssh/tc2_backup_ed25519。
set -uo pipefail

DEST=root@119.45.119.164
KEY=/root/.ssh/tc2_backup_ed25519
SSH="ssh -i $KEY -o BatchMode=yes -o StrictHostKeyChecking=accept-new"

REF_SRC_DIR=/srv/medradar/var/backup/reference
RADAR_SRC_DIR=/srv/medradar/data/radar/backups
REF_DEST=/srv/offsite/medradar/reference
RADAR_DEST=/srv/offsite/medradar/radar

REF=$(ls -1t "$REF_SRC_DIR"/reference-*.db 2>/dev/null | head -1)
RADAR=$(ls -1t "$RADAR_SRC_DIR"/radar-*.db 2>/dev/null | head -1)

[ -n "$REF" ] || { echo "no reference backup found"; exit 2; }
[ -n "$RADAR" ] || { echo "no radar backup found"; exit 2; }

echo "reference: $(basename "$REF") $(stat -c%s "$REF") bytes"
echo "radar:     $(basename "$RADAR") $(stat -c%s "$RADAR") bytes"

# --partial：断了可以续；-I：沿用同一把钥匙
for pair in "$REF:$REF_DEST" "$RADAR:$RADAR_DEST"; do
  src=${pair%%:*}
  dst=${pair#*:}
  echo "--- rsync $(basename "$src") ---"
  rsync -a --partial --inplace -e "$SSH" "$src" "$DEST:$dst/" || { echo "rsync failed: $src"; exit 3; }
  local_sum=$(sha256sum "$src" | awk '{print $1}')
  remote_sum=$($SSH "$DEST" "sha256sum $dst/$(basename "$src") 2>/dev/null | awk '{print \$1}'")
  if [ "$local_sum" = "$remote_sum" ]; then
    echo "OK sha256 $local_sum"
  else
    echo "MISMATCH local=$local_sum remote=$remote_sum"
    exit 4
  fi
done

echo "--- 远端占用 ---"
$SSH "$DEST" "du -sh /srv/offsite/medradar/*; df -h / | tail -1"
echo "done"
