#!/bin/bash
# Harvest open-access full text for the device topics this platform tracks.
set -u
PY=/srv/medradar/intel-venv/bin/python
T=/srv/medradar/radar/releases/app-intel/tools/fulltext.py
OUT=/srv/medradar/intel/papers
for q in "catheter" "patient monitoring" "surgical robot" "implant" "stent" \
         "ventilator" "cardiac valve" "wearable sensor" "endoscope" "orthopedic implant"; do
  echo "=== $q ==="
  $PY "$T" --source europepmc --query "$q" --limit 300 --out "$OUT" 2>&1 | tail -8
done
echo "=== 预印本 ==="
$PY "$T" --source preprints --days 21 --limit 400 --out "$OUT" 2>&1 | tail -8
echo "=== 汇总 ==="
$PY "$T" --status --out "$OUT"
