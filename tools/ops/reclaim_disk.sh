#!/bin/bash
# 磁盘救急：保留每一类最新的副本，删掉已被取代的旧副本。
# 只动 backup 类文件（生产数据文件、release、reference_slim.db 都不碰）。
set -uo pipefail

echo "  === 删除前 ==="
df -h / | tail -1

KEEP_DATA=2      # data 日备份保留最新 2 份
KEEP_REF=1       # reference 备份保留最新 1 份

# 1) reference 备份：按时间排序，删掉除最新 KEEP_REF 之外的
mapfile -t refs < <(ls -1t /srv/medradar/var/backup/reference/*.db 2>/dev/null)
i=0
for f in "${refs[@]:-}"; do
  [ -z "$f" ] && continue
  i=$((i+1))
  if [ "$i" -gt "$KEEP_REF" ]; then
    sz=$(du -h "$f" | cut -f1)
    rm -f "$f" "$f-shm" "$f-wal"
    echo "    删 reference 旧副本 $(basename "$f") ($sz)"
  fi
done

# 2) data 日备份：保留最新 KEEP_DATA 个目录
mapfile -t datas < <(ls -1dt /srv/medradar/var/backup/data/data-backup-* 2>/dev/null)
i=0
for d in "${datas[@]:-}"; do
  [ -z "$d" ] && continue
  i=$((i+1))
  if [ "$i" -gt "$KEEP_DATA" ]; then
    sz=$(du -sh "$d" | cut -f1)
    rm -rf "$d"
    echo "    删 data 旧备份 $(basename "$d") ($sz)"
  fi
done

# 3) 顶层那份 11-30 的 reference 副本（没有任何脚本引用）
STRAY=/srv/medradar/backup_ref_1796047730.db
if [ -f "$STRAY" ]; then
  sz=$(du -h "$STRAY" | cut -f1)
  rm -f "$STRAY"
  echo "    删无引用副本 backup_ref_1796047730.db ($sz)"
fi

echo "  === 删除后 ==="
df -h / | tail -1
echo "  === 保留情况 ==="
ls -1t /srv/medradar/var/backup/reference/*.db 2>/dev/null | head -2 | sed 's/^/    ref: /'
ls -1dt /srv/medradar/var/backup/data/data-backup-* 2>/dev/null | head -3 | sed 's/^/    data: /'
