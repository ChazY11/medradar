#!/bin/bash
# 证明缓存旁路生效：不带头的第 2、3 次应显著更快（命中缓存）；带头的每次都应重新渲染。
set -uo pipefail
PAGE=http://127.0.0.1:8791/radar
echo "  不带自检头（应命中缓存）:"
for i in 1 2 3; do
  curl -s -o /dev/null -w "    第 $i 次 %{time_total}s\n" --max-time 180 "$PAGE"
done
echo "  带自检头（应每次重新渲染）:"
for i in 1 2 3; do
  curl -s -o /dev/null -H 'X-Medradar-Selfcheck: 1' -w "    第 $i 次 %{time_total}s\n" --max-time 180 "$PAGE"
done
