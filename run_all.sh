#!/usr/bin/env bash
# Rebuild everything from data/raw/sparcs_inpatient_2024.csv
set -euo pipefail
cd "$(dirname "$0")"
python src/01_load_raw.py
sqlite3 data/sparcs.db < sql/02_clean_heart_failure.sql
sqlite3 -header -csv data/sparcs.db "SELECT * FROM cohort_flow" > data/processed/cohort_flow.csv
sqlite3 data/sparcs.db < sql/03_hospital_summary.sql > /dev/null
python src/04_risk_adjust.py
python src/05_figures.py
echo "Done."
