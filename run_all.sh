#!/usr/bin/env bash
# Run the whole project in order: pipeline -> analyses -> heatmaps.
# Usage (from the repo root, with the virtual environment active):
#     bash run_all.sh            # build everything
#     bash run_all.sh --dashboard  # build everything, then open the dashboard
#
# set -e stops at the first failing step, so a broken step can't
# leave the dashboard showing stale results from an earlier run.
set -euo pipefail
cd "$(dirname "$0")"

if [ -d .venv ] && [ -z "${VIRTUAL_ENV:-}" ]; then
    source .venv/bin/activate        # use the project's environment if it isn't active
fi

step() { echo; echo "=== [$1/4] $2 ==="; }

step 1 "Pipeline: extract -> transform -> validate -> load"
python run_pipeline.py

step 2 "Regressions"
python analysis/model.py | tail -3

step 3 "Missing-scan check"
python analysis/missing_bmd.py | tail -1

step 4 "Correlation heatmaps"
python analysis/heatmap.py

echo; echo "All steps finished. Results are in data/swan.db and figures/."

if [ "${1:-}" = "--dashboard" ]; then
    streamlit run dashboard/app.py
fi
