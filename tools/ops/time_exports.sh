#!/bin/bash
# 量三家公司的 CSV 导出耗时（检查器里每家 6 项）。
set -uo pipefail
for Q in 美敦力 强生 波士顿科学; do
  t=$(curl -s -o /dev/null -H 'X-Medradar-Selfcheck: 1' -w '%{time_total}' --max-time 300 \
      --get --data-urlencode "q=$Q" 'http://127.0.0.1:8791/download?format=csv')
  printf '    export %-12s %s s\n' "$Q" "$t"
done
