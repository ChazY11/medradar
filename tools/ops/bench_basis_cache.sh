#!/bin/bash
# 量冷/热两次：冷=没有缓存文件，热=命中指纹缓存。
PY=/srv/medradar/radar-venv/bin/python
CACHE=/srv/medradar/var/basis_cache.json
SCRIPT=/tmp/bc95.py

rm -f "$CACHE"
t0=$(date +%s%N)
out1=$($PY "$SCRIPT" 2>&1 | head -1)
t1=$(date +%s%N)
echo "  冷启动（无缓存）: $(( (t1-t0)/1000000 )) ms · $out1"
echo "  缓存文件: $(test -f "$CACHE" && echo 存在 || echo 不存在) $(test -f "$CACHE" && stat -c%s "$CACHE" || echo 0) 字节"

t2=$(date +%s%N)
out2=$($PY "$SCRIPT" 2>&1 | head -1)
t3=$(date +%s%N)
echo "  第二次（命中）:   $(( (t3-t2)/1000000 )) ms · $out2"

# 模拟数据变化：改动库的 mtime，缓存必须失效并重算
touch /srv/medradar/reference_slim.db
t4=$(date +%s%N)
out3=$($PY "$SCRIPT" 2>&1 | head -1)
t5=$(date +%s%N)
echo "  指纹变化后:       $(( (t5-t4)/1000000 )) ms · $out3"
