#!/bin/bash
# 逐个页面量「带自检头」的耗时，找出检查器 55 秒里的大头。
set -uo pipefail
for P in radar ops sources preprints areas map lineage code trials compare answer; do
  t=$(curl -s -o /dev/null -H 'X-Medradar-Selfcheck: 1' -w '%{time_total}' --max-time 300 "http://127.0.0.1:8791/$P")
  printf "    /%-12s %s s\n" "$P" "$t"
done
echo "  设备页（6 台）："
for DI in 70681490225747 03573026531003 30840143904473 00724995089511 07613327672398 36927675519888; do
  t=$(curl -s -o /dev/null -H 'X-Medradar-Selfcheck: 1' -w '%{time_total}' --max-time 300 "http://127.0.0.1:8791/device?query=$DI")
  printf "    /device %-16s %s s\n" "$DI" "$t"
done
