#!/bin/sh
# MedRadar Daily: generate one dated industry brief. Lives outside the release, like preprint_nightly.sh, so a deploy of
# a different branch does not remove it. This only produces the JSON; the page that reads it ships in the release.
set -eu
export MEDRADAR_REFERENCE_DB=/srv/medradar/reference_slim.db
export DEEPSEEK_API_KEY="$(grep -m1 '^DEEPSEEK_API_KEY=' /srv/medradar/.env 2>/dev/null | cut -d= -f2-)"
export DEEPSEEK_MODEL="$(grep -m1 '^DEEPSEEK_MODEL=' /srv/medradar/.env 2>/dev/null | cut -d= -f2-)"
: "${DEEPSEEK_MODEL:=deepseek-flash}"
OUT=/srv/medradar/data/radar/daily
mkdir -p "$OUT"
DATE=$(date +%F)
exec /srv/medradar/radar-venv/bin/python /srv/medradar/intel/daily_collect.py \
    --date "$DATE" --db /srv/medradar/reference_slim.db --llm \
    --out "$OUT/$DATE.json"