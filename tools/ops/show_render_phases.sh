#!/bin/bash
# 读器械页的 x-render-phases，看 12 秒落在哪个阶段。
set -uo pipefail
DI=00724995089511
echo "  请求 /device?query=$DI（新鲜渲染）"
curl -s -D /tmp/hdr.txt -o /dev/null -H 'X-Medradar-Fresh: 1' --max-time 300 \
  "http://127.0.0.1:8791/device?query=$DI"
grep -i 'x-render-phases\|x-response-time' /tmp/hdr.txt | sed 's/^/    /'
