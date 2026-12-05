#!/bin/bash
# 同一台机器上，交替各跑两次，避免偶发抖动影响结论。
PY=/srv/medradar/radar-venv/bin/python
cd /srv/medradar/radar/releases/intel-v4-202611231850 || exit 1
for i in 1 2; do
  for pair in "旧版（无头、两次扫描）:/tmp/old_bc.py" "新版（带头、单次扫描）:/tmp/new_bc2.py"; do
    label=${pair%%:*}
    script=${pair#*:}
    t0=$(date +%s%N)
    line=$($PY "$script" 2>&1 | head -1)
    t1=$(date +%s%N)
    ms=$(( (t1 - t0) / 1000000 ))
    printf "  第%s轮 %-26s %6s ms  %s\n" "$i" "$label" "$ms" "$line"
  done
done
