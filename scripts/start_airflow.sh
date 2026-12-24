#!/usr/bin/env bash
# Start Airflow for this project. The web page is at http://localhost:8080 (this machine only).
set -euo pipefail
cd "$(dirname "$0")/.."
export AIRFLOW_HOME="$PWD/.airflow"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__API__HOST=127.0.0.1
# caffeinate stops macOS from idle-sleeping while Airflow runs (macOS only).
exec caffeinate -is uv run airflow standalone
