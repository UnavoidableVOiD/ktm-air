from datetime import timedelta
from pathlib import Path

import pendulum
from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
UV = "uv"  # Use full path (e.g. /Users/void/.local/bin/uv) if Airflow runs without your shell PATH
# Fetch the day before the run, in Kathmandu time (UTC+5:45, no daylight saving).
# Today's hours are partly forecasts and must not be stored as history.
# Manual runs have no logical date or `ds` in Airflow 3, so fall back to run_after.
DAY = (
    "{{ ((dag_run.logical_date or dag_run.run_after)"
    " + macros.timedelta(hours=5, minutes=45, days=-1)).strftime('%Y-%m-%d') }}"
)

default_args = {
    "owner": "prabhat",
    "depends_on_past": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="ktm_air_daily",
    description="Daily extraction, loading, and dbt build for Kathmandu air quality and weather.",
    default_args=default_args,
    start_date=pendulum.datetime(2026, 12, 23, tz="Asia/Kathmandu"),
    schedule="0 7 * * *",  # 07:00 Asia/Kathmandu
    catchup=True,
    max_active_runs=1,
    tags=["kathmandu", "air-quality", "weather", "dbt"],
) as dag:

    fetch_and_load_air = BashOperator(
        task_id="fetch_and_load_air",
        bash_command=(
            f"cd {PROJECT_ROOT} && "
            f"{UV} run python ingest/extract.py --source open_meteo_air --start {DAY} --end {DAY} && "
            f"{UV} run python ingest/load.py "
            f"--file data/raw/open_meteo_air_{DAY}_{DAY}.json "
            f"--source open_meteo_air --start {DAY} --end {DAY}"
        ),
    )

    fetch_and_load_weather = BashOperator(
        task_id="fetch_and_load_weather",
        bash_command=(
            f"cd {PROJECT_ROOT} && "
            f"{UV} run python ingest/extract.py --source open_meteo_weather --start {DAY} --end {DAY} && "
            f"{UV} run python ingest/load.py "
            f"--file data/raw/open_meteo_weather_{DAY}_{DAY}.json "
            f"--source open_meteo_weather --start {DAY} --end {DAY}"
        ),
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=(
            f"cd {PROJECT_ROOT} && "
            f"{UV} run dbt build --project-dir dbt --profiles-dir dbt"
        ),
    )

    export_data = BashOperator(
        task_id="export_data",
        bash_command=f"cd {PROJECT_ROOT} && {UV} run python scripts/export_data.py",
    )

    forecast = BashOperator(
        task_id="forecast",
        bash_command=f"cd {PROJECT_ROOT} && {UV} run python ml/forecast.py",
    )

    [fetch_and_load_air, fetch_and_load_weather] >> dbt_build >> [export_data, forecast]
