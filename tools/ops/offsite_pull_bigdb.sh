#!/bin/bash
# 在 tc2 上跑：慢速拉取大库备份（可续传），校验 sha256，解压后做 SQLite 完整性检查。
# 为什么慢也做：链路实测约 15 KB/s，但这是唯一一条两台机器之间的通路；压缩后 150 MB ≈ 2.8 小时，
# 后台跑不影响任何页面。跑完留下 /srv/offsite/medradar/logs/ 里的记录。
set -uo pipefail
SRC=root@170.106.142.49
KEY=/root/.ssh/tc_pull_ed25519
SSH="ssh -i $KEY -o BatchMode=yes -o StrictHostKeyChecking=accept-new"
DEST=/srv/offsite/medradar/radar
DBDIR=/srv/offsite/medradar/restore
LOGS=/srv/offsite/medradar/logs
mkdir -p "$DEST" "$DBDIR" "$LOGS"

pull_one() {
  local remote=$1 name=$2 want_sha=$3
  echo "=== $(date -u +%FT%TZ) 拉取 $name ==="
  local t0=$(date +%s)
  rsync -a --partial --inplace --timeout=120 -e "$SSH" "$SRC:$remote" "$DEST/" || { echo "  rsync 失败"; return 3; }
  local dt=$(( $(date +%s) - t0 ))
  local got=$(sha256sum "$DEST/$name" | awk '{print $1}')
  local sz=$(stat -c%s "$DEST/$name")
  echo "  收到 $sz 字节，用时 ${dt}s"
  if [ "$want_sha" != "$got" ]; then
    echo "  SHA 不符：期望 $want_sha 实得 $got"
    return 4
  fi
  echo "  SHA 一致 $got"
  return 0
}

RADAR_GZ_NAME=radar_snapshot.db.gz
RADAR_REMOTE=/srv/medradar/var/backup/$RADAR_GZ_NAME
RADAR_SHA=$($SSH "$SRC" "sha256sum $RADAR_REMOTE" | awk '{print $1}')
echo "远端 $RADAR_GZ_NAME sha256=$RADAR_SHA"

if pull_one "$RADAR_REMOTE" "$RADAR_GZ_NAME" "$RADAR_SHA"; then
  echo "--- 解压并做完整性检查 ---"
  gunzip -c "$DEST/$RADAR_GZ_NAME" > "$DBDIR/radar.db" || echo "  解压失败"
  if [ -f "$DBDIR/radar.db" ]; then
    echo "  解压后 $(stat -c%s "$DBDIR/radar.db") 字节"
    python3 - "$DBDIR/radar.db" <<'PY'
import sqlite3, sys
path = sys.argv[1]
c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
ok = c.execute("PRAGMA integrity_check").fetchone()[0]
obs = c.execute("SELECT COUNT(*) FROM observation").fetchone()[0]
chg = c.execute("SELECT COUNT(*) FROM observation_change").fetchone()[0]
print(f"  integrity_check: {ok}")
print(f"  observation {obs:,} · observation_change {chg:,}")
c.close()
PY
  fi
else
  echo "  雷达库未完成，留待下次续传"
fi

{
  echo "at=$(date -u +%FT%TZ)"
  echo "radar_gz=$(stat -c%s "$DEST/$RADAR_GZ_NAME" 2>/dev/null || echo 0)"
  echo "radar_db=$(stat -c%s "$DBDIR/radar.db" 2>/dev/null || echo 0)"
} > "$LOGS/last_pull.txt"
cat "$LOGS/last_pull.txt"
du -sh "$DEST" "$DBDIR" 2>/dev/null
df -h / | tail -1
