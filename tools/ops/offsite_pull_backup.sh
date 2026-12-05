#!/bin/bash
# 异地备份（拉取模式）：在 tc2 上运行，主动从 tc 拉最新的参考库与雷达库备份，并逐字节核对。
#
# 为什么是"拉"而不是"推"——实测（2026-12-05）：
#   tc 推 tc2      20 MB 卡住，实测约 16 KB/s
#   本机 推 tc2    10 MB / 241 s = 41 KB/s（受家宽上行限制）
#   tc2 拉 tc      20 MB / 3.8 s = 4888 KB/s
# 同一条链路，方向不同差 300 倍。备份因此由接收端发起。
set -uo pipefail

SRC=root@170.106.142.49
KEY=/root/.ssh/tc_pull_ed25519
SSH="ssh -i $KEY -o BatchMode=yes -o StrictHostKeyChecking=accept-new"

REF_DIR=/srv/medradar/var/backup/reference
RADAR_DIR=/srv/medradar/data/radar/backups
REF_DEST=/srv/offsite/medradar/reference
RADAR_DEST=/srv/offsite/medradar/radar
STATE=/srv/offsite/medradar/state
SMALL_DEST=/srv/offsite/medradar/small

mkdir -p "$REF_DEST" "$RADAR_DEST" "$SMALL_DEST" "$STATE"

echo "=== 1/3 最新的两个数据库备份 ==="
for pair in "$REF_DIR/reference:$REF_DEST" "$RADAR_DIR/radar:$RADAR_DEST"; do
  src_dir=${pair%%:*}
  dest=${pair#*:}
  latest=$($SSH "$SRC" "ls -1t $src_dir-*.db 2>/dev/null | head -1")
  [ -n "$latest" ] || { echo "  跳过：$src_dir 下没有备份"; continue; }
  name=$(basename "$latest")
  echo "  $name"
  t0=$(date +%s)
  rsync -a --partial --inplace -e "$SSH" "$SRC:$latest" "$dest/" || { echo "  拉取失败"; exit 3; }
  t1=$(date +%s)
  local_sum=$(sha256sum "$dest/$name" | awk '{print $1}')
  remote_sum=$($SSH "$SRC" "sha256sum $latest" | awk '{print $1}')
  size=$(stat -c%s "$dest/$name")
  if [ "$local_sum" = "$remote_sum" ]; then
    echo "  OK sha256 $local_sum · $size 字节 · $((t1-t0)) 秒 · $((size/1024/(t1-t0+1))) KB/s"
  else
    echo "  校验失败 local=$local_sum remote=$remote_sum"; exit 4
  fi
done

echo "=== 2/3 小而不可再生的状态文件 ==="
small_files="
/srv/medradar/data/radar/k510_lineage.json
/srv/medradar/data/radar/map_page.json
/srv/medradar/data/radar/nightly.jsonl
/srv/medradar/data/radar/selfcheck_history.jsonl
/srv/medradar/data/radar/bodyless.json
/srv/medradar/data/radar/number_census_baseline.json
"
for f in $small_files; do
  $SSH "$SRC" "test -f $f" || { echo "  缺 $f（跳过）"; continue; }
  rsync -a -e "$SSH" "$SRC:$f" "$SMALL_DEST/" && echo "  $(basename "$f") $(stat -c%s "$SMALL_DEST/$(basename "$f")") 字节"
done

echo "=== 3/3 落一份状态 ==="
{
  echo "at=$(date -u +%FT%TZ)"
  echo "host=$(hostname)"
  echo "ref=$(ls -1t $REF_DEST/*.db 2>/dev/null | head -1)"
  echo "radar=$(ls -1t $RADAR_DEST/*.db 2>/dev/null | head -1)"
} > "$STATE/last_offsite_sync.txt"
cat "$STATE/last_offsite_sync.txt"
du -sh "$REF_DEST" "$RADAR_DEST" "$SMALL_DEST" 2>/dev/null
df -h / | tail -1
