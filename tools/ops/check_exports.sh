#!/bin/bash
# 导出接口健康检查：两个格式各取一次，打印状态码、耗时、字节数与首行。
BASE=http://127.0.0.1:8791
for path in \
  "/download?kind=compare&format=csv&q=Medtronic,Stryker" \
  "/download?kind=compare&format=markdown&q=Medtronic,Stryker" \
  "/download?kind=company&format=csv&q=Medtronic" ; do
  out=$(mktemp)
  code=$(curl -s -o "$out" -w "%{http_code}|%{time_total}|%{size_download}" --max-time 150 "$BASE$path")
  echo "  $path"
  echo "     $code"
  echo "     首行: $(head -1 "$out" | cut -c1-90)"
  rm -f "$out"
done
