#!/bin/bash
# 只搬"小而不可再生"的状态文件（几 MB），大库另走压缩长传。
set -uo pipefail
SRC=root@170.106.142.49
KEY=/root/.ssh/tc_pull_ed25519
SSH="ssh -i $KEY -o BatchMode=yes -o StrictHostKeyChecking=accept-new"
DEST=/srv/offsite/medradar/small
mkdir -p "$DEST"

FILES="
/srv/medradar/data/radar/k510_lineage.json
/srv/medradar/data/radar/map_page.json
/srv/medradar/data/radar/bodyless.json
/srv/medradar/data/radar/nightly.jsonl
/srv/medradar/data/radar/selfcheck_history.jsonl
/srv/medradar/data/radar/code_stats.json
/srv/medradar/data/radar/number_census_baseline.json
/srv/medradar/var/radar/selfcheck_history.jsonl
"
ok=0; miss=0
for f in $FILES; do
  if ! $SSH "$SRC" "test -f $f" 2>/dev/null; then
    echo "  缺: $f"
    miss=$((miss+1))
    continue
  fi
  t0=$(date +%s)
  if rsync -a --partial -e "$SSH" "$SRC:$f" "$DEST/" 2>/dev/null; then
    n=$(basename "$f")
    sz=$(stat -c%s "$DEST/$n")
    lsum=$(sha256sum "$DEST/$n" | awk '{print $1}')
    rsum=$($SSH "$SRC" "sha256sum $f" | awk '{print $1}')
    if [ "$lsum" = "$rsum" ]; then
      echo "  OK $n  $sz 字节  $(( $(date +%s) - t0 )) 秒"
      ok=$((ok+1))
    else
      echo "  校验失败 $n"
    fi
  else
    echo "  拉取失败: $f"
  fi
done
echo "--- 小结：成功 $ok，缺失 $miss ---"
du -sh "$DEST"
ls -1 "$DEST"
