#!/bin/sh
set -u
REL=/srv/medradar/radar/releases/intel-v4-202611231850
export MEDRADAR_REFERENCE_DB=/srv/medradar/reference_slim.db
/srv/medradar/radar-venv/bin/python "$REL/tools/google_patents.py" --top-companies "$1" --pages "$2"
