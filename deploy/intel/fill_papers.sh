#!/bin/sh
# Expand the paper corpus along the device domains this store actually holds.
# europepmc answered 200 while Google Patents had already started returning 503 to this host;
# measured 2026-11-25: 20 candidates -> 9 stored, 11 already cached, 0 failed.
set -u
PY=/srv/medradar/radar-venv/bin/python
REL=/srv/medradar/radar/releases/intel-v4-202611231850
OUT=/srv/medradar/intel/papers
for q in \
  'spinal fusion AND open access' \
  'pedicle screw AND open access' \
  'total knee arthroplasty AND open access' \
  'hip arthroplasty AND open access' \
  'dental implant AND open access' \
  'cardiac rhythm AND open access' \
  'patient monitoring AND open access' \
  'catheter AND open access' \
  'surgical navigation AND open access' \
  'orthopedic implant AND open access'
do
  echo "=== $q"
  "$PY" "$REL/tools/fulltext.py" --source europepmc --query "$q" --limit 120 --out "$OUT" 2>&1 | tail -8
done
echo "=== reindex"
"$PY" "$REL/tools/papers_index.py" --corpus "$OUT" 2>&1 | tail -4
