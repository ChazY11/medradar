#!/bin/sh
# MedRadar Daily: generate one dated industry brief. Lives outside the release, like preprint_nightly.sh, so a deploy of
# a different branch does not remove it. This only produces the JSON; the page that reads it ships in the release.
set -eu
export MEDRADAR_REFERENCE_DB=/srv/medradar/reference_slim.db
# Where runtime data lives, so the seen-index is not written inside the release.
export MEDRADAR_RADAR_DIR=/srv/medradar/data/radar
export DEEPSEEK_API_KEY="$(grep -m1 '^DEEPSEEK_API_KEY=' /srv/medradar/.env 2>/dev/null | cut -d= -f2-)"
export DEEPSEEK_MODEL="$(grep -m1 '^DEEPSEEK_MODEL=' /srv/medradar/.env 2>/dev/null | cut -d= -f2-)"
: "${DEEPSEEK_MODEL:=deepseek-flash}"
OUT=/srv/medradar/data/radar/daily
mkdir -p "$OUT"
DATE=$(date +%F)
# Round 366. This ran `/srv/medradar/intel/daily_collect.py`, a **copy** taken from `deploy/intel/` at the
# moment that file was created. Measured 2026-12-06: a fix to `tools/daily_collect.py` did not reach the box,
# because the deploy installs `deploy/intel/*` and the two copies had already diverged - the runner kept
# executing the old logic while every test passed against the new one. The release carries `tools/`, so the
# runner reads the file from the release through the stable `app` symlink: one source of truth, no copy to drift.
exec /srv/medradar/radar-venv/bin/python /srv/medradar/radar/app/tools/daily_collect.py \
    --date "$DATE" --db /srv/medradar/reference_slim.db --llm \
    --out "$OUT/$DATE.json"