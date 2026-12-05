#!/bin/bash
# 在 tc 上做一份一致的雷达库快照并压缩，供 tc2 慢速拉取（链路约 15 KB/s，必须能续传）。
# tc 上没有 sqlite3 命令行，用 Python 的 backup API（服务在线也安全）。
set -uo pipefail
SRC=/srv/medradar/data/radar/radar.db
OUT=/srv/medradar/var/backup/radar_snapshot.db
GZ=$OUT.gz
PY=/srv/medradar/radar-venv/bin/python

df -h / | tail -1
echo "--- 一致性快照（Python backup API）---"
rm -f "$OUT"
"$PY" - "$SRC" "$OUT" <<'PY'
import sqlite3, sys
src, dst = sys.argv[1], sys.argv[2]
s = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
d = sqlite3.connect(dst)
with d:
    s.backup(d)
d.close(); s.close()
print("  快照 ok")
PY
[ -f "$OUT" ] || { echo "  快照失败"; exit 2; }
echo "  大小 $(stat -c%s "$OUT") 字节"

echo "--- 压缩（gzip -1）---"
rm -f "$GZ"
t0=$(date +%s)
gzip -1 -c "$OUT" > "$GZ"
t1=$(date +%s)
echo "  压缩后 $(stat -c%s "$GZ") 字节，用时 $((t1-t0)) 秒"
sha256sum "$GZ" | tee /tmp/radar_snapshot.sha256
rm -f "$OUT"
df -h / | tail -1
