#!/bin/bash
# 测拉取速率
f=$(ls -1t /srv/offsite/medradar/reference/*.db 2>/dev/null | head -1)
[ -n "$f" ] || { echo "  还没有文件"; exit 0; }
s1=$(stat -c%s "$f")
sleep 30
s2=$(stat -c%s "$f")
d=$(( (s2 - s1) / 1024 ))
echo "  30 秒增长 ${d} KB → $(( d / 30 )) KB/s"
echo "  当前文件 $(( s2 / 1024 / 1024 )) MB"
