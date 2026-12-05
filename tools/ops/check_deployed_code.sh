#!/bin/bash
# 核对：部署的文件时间 vs 服务进程启动时间（是不是加载了旧代码）
REL=/srv/medradar/radar/releases/intel-v4-202611231850
echo "  pages.py 修改时间: $(stat -c %y "$REL/medradar/radar/pages.py")"
echo "  服务启动时间:     $(systemctl show medradar-radar-web -p ActiveEnterTimestamp --value)"
PID=$(systemctl show medradar-radar-web -p MainPID --value)
echo "  主进程:           $PID"
echo "  进程启动:         $(ps -o lstart= -p "$PID")"
echo "  进程打开的 pages.py:"
ls -l /proc/"$PID"/cwd 2>/dev/null | sed 's/^/    /'
grep -c "受让人未命中" "$REL/medradar/radar/pages.py" | sed 's/^/    文件里出现次数: /'
