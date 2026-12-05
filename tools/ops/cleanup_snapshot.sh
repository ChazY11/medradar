#!/bin/bash
# 异地副本已校验通过 → 删掉 tc 上的 150 MB 压缩快照，把磁盘还回去。
set -uo pipefail
GZ=/srv/medradar/var/backup/radar_snapshot.db.gz

echo "  删除前:"
df -h / | tail -1
ls -l "$GZ" 2>/dev/null | awk '{print "    快照 "$5" 字节"}'

if [ -f "$GZ" ]; then
  rm -f "$GZ"
  echo "  已删除 $GZ"
else
  echo "  快照已不在"
fi

echo "  删除后:"
df -h / | tail -1
