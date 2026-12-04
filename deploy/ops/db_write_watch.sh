#!/bin/sh
# Record who holds the reference store, every minute, so the next incident has a timeline instead of one stack line.
#
# Round 49 of the 200-round programme, continuing K-21. On 2026-12-04 the store was written at 20:58 while the web service held it open, and from
# 20:59:40 every page needing a new connection failed with `sqlite3.OperationalError: unable to open database file`. Four minutes of 500s. When
# the dust settled the cause could not be established: by then nothing was holding the file in an unusual way, and `journalctl` had no record of
# who wrote it. The lesson is not "investigate faster" - it is that the evidence has to be collected **before** anyone knows they need it.
#
# So this runs every minute and appends one line: the file's size and modification time, and every process holding it open. One line per minute
# is about 2 MB a year; the script truncates itself past 5 MB.
#
# What it cannot do, stated here because a watch that overstates itself is worse than none: it samples once a minute, so a writer that opens,
# writes and closes inside the same minute leaves only the mtime change and no holder. That case is visible (`mtime` moved, no holder) but not
# attributable.
set -eu

DB="${MEDRADAR_REFERENCE_DB:-/srv/medradar/reference_slim.db}"
LOG="${MEDRADAR_DB_WATCH_LOG:-/srv/medradar/data/radar/db_watch.log}"
MAX_BYTES=5000000

if [ ! -f "$DB" ]; then
    printf '%s 说不了：%s 不存在\n' "$(date -Is)" "$DB"
    exit 0
fi

# size · mtime · inode - the three facts that say "this file was replaced" versus "this file was written in place".
FACTS=$(stat -c '%s %y %i' "$DB" 2>/dev/null || echo '? ? ?')

# fuser -v lists every process with the file open; its absence (fuser not installed) is reported rather than silently omitted.
if command -v fuser >/dev/null 2>&1; then
    HOLDERS=$(fuser -v "$DB" 2>&1 | tr '\n' ' ' | sed 's/  */ /g')
    [ -n "$HOLDERS" ] || HOLDERS="无人持有"
else
    HOLDERS="说不了：没有 fuser"
fi

printf '%s size_mtime_inode=[%s] holders=[%s]\n' "$(date -Is)" "$FACTS" "$HOLDERS" >> "$LOG"

SIZE=$(wc -c < "$LOG" 2>/dev/null || echo 0)
if [ "$SIZE" -gt "$MAX_BYTES" ]; then
    tail -c 2000000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
fi
