#!/bin/bash
# 量「数据变化后的第一次检查」：冷、预热、预热后再检查。
PY=/srv/medradar/radar-venv/bin/python
CACHE=/srv/medradar/var/basis_cache.json
SCRIPT=/tmp/bc96.py

rm -f "$CACHE"
t0=$(date +%s%N); out1=$($PY "$SCRIPT" 2>&1 | head -1); t1=$(date +%s%N)
echo "  1) 冷（无缓存）           $(( (t1-t0)/1000000 )) ms · $out1"

rm -f "$CACHE"
touch /srv/medradar/reference_slim.db   # 模拟夜间数据变化
t2=$(date +%s%N); warm=$($PY "$SCRIPT" --warm 2>&1 | tail -1); t3=$(date +%s%N)
echo "  2) --warm 预热            $(( (t3-t2)/1000000 )) ms · $warm"

t4=$(date +%s%N); out2=$($PY "$SCRIPT" 2>&1 | head -1); t5=$(date +%s%N)
echo "  3) 预热后的第一次检查      $(( (t5-t4)/1000000 )) ms · $out2"

t6=$(date +%s%N); out3=$($PY "$SCRIPT" 2>&1 | head -1); t7=$(date +%s%N)
echo "  4) 再跑一次               $(( (t7-t6)/1000000 )) ms · $out3"
