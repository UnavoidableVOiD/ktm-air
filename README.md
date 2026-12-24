# Kathmandu air and weather tracker

## Problem
Everyone in Kathmandu knows when the air is bad: you just look outside and sigh. Problem is, "today looks kind of apocalyptic" isn't exactly a reliable metric when you want to know if it's actually worse than last week, last year, or just your lungs giving up.

So this pulls hourly air quality and weather data every day and hoard the history to answer two things:

1. Has the air been getting worse (according to the model), or are we just losing our patience faster?
2. Can a model predict tomorrow's PM2.5 better than the classic "idk, probably the same as today"?

**Status:** collection, storage, tests, dashboard and forecast work. The pipeline runs on a laptop, so it only collects while that machine is on. The public dashboard updates only when new data files are pushed.

**Live dashboard:** https://ktm.prabhat-acharya.com.np (backup: https://ktm-air-ocfv5vzqffeauhujjcmfei.streamlit.app)

![Dashboard](docs/dashboard.png)

## Flow

```mermaid
flowchart LR
    A[Open-Meteo APIs] -->|Python, daily via Airflow| B[(raw.api_responses<br>JSON as received)]
    B -->|dbt: unpack, deduplicate, test| C[(hourly and daily tables)]
    C --> D[CSV export]
    C --> E[scikit-learn forecast]
    D --> F[Streamlit dashboard]
    E --> F
```

## About the data
Air quality and weather figures are model estimates (air quality from CAMS), **not sensor readings in Kathmandu**. History starts on 5 August 2022 for one location (27.7172 N, 85.3240 E). Wind speed is in km/h.

Data by [Open-Meteo.com](https://open-meteo.com/), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Higher averages in early 2025 and 2026 than in 2023 and 2024 should not yet be read as the air getting worse: a change in the underlying model has not been ruled out.

## Forecast
Target: the next day's average PM2.5. The model predicts the change from today, using PM2.5 today, yesterday and over the past week, today's weather, and the time of year. The model (ridge regression or random forest) was chosen by time-ordered cross-validation on older data, then scored on the 365 days from 24 December 2025 to 23 December 2026.

| | Mean absolute error | RMSE | Right side of 40 µg/m³ |
|---|---|---|---|
| Ridge regression | 6.64 | 8.83 | 90.4% |
| Same as the day before | 6.93 | 9.35 | 90.7% |

The model's average error is about 4% lower, but it is no better at saying whether a day will exceed Nepal's standard. It does not use tomorrow's weather forecast, which is the obvious next thing to try.

## Query timings
PostgreSQL 17 on a MacBook Air with 8 GB RAM, warm cache, median of 7 runs of `EXPLAIN (ANALYZE, BUFFERS)`. Full plans are in `docs/`; rerun with `scripts/time_queries.py`.

| Query | Views (before) | Tables | Tables + index | Buffer pages, before to after |
|---|---|---|---|---|
| Daily averages | 1458 ms | 0.5 ms | 0.6 ms | 234,693 to 16 |
| Hour-of-day profile | 706 ms | 33 ms | 35 ms | 117,429 to 320 |
| Daily rainfall | 718 ms | 9.6 ms | 11 ms | 128,580 to 384 |
| Last 7 days, hourly | 17 ms | 0.9 ms | 0.01 ms | 741 to 5 |

- **Cause:** the dbt models were views, so every read unpacked the stored JSON again, going back to the large `jsonb` value for each hour.
- **Tables** fixed that. The cost is that new raw data only appears after `dbt build`, which the daily run does.
- **The index** on `observed_at` helps only the query that filters by time. The others read every row, so their small differences are noise.

## Failures and fixes
| Date | What broke | How I found it | Fix |
|---|---|---|---|
| 2026-12-23 | Deliberate test: ran the backfill with Wi-Fi off | All 3 months failed with a DNS error and were listed at the end; stored data was unchanged | Reran when online; no retry logic yet |
| 2026-12-23 | A DAG test showed success but ran no tasks | It finished in 0.03s | The date was before the DAG's `start_date`; use `backfill.py` for past dates |
| 2026-12-24 | The 07:00 scheduled run did not happen on time | At 09:34 there was no run and the latest data was 22 December | Airflow was not running; `catchup` ran the missed slot after a restart. Still needs an always-on host |
| 2026-12-24 | Manually triggered runs failed: `ds` is undefined without a logical date | Fetch tasks failed while testing new DAG steps | Compute the day from `logical_date`, falling back to `run_after` |


## Run it
Needs macOS or Linux, [uv](https://docs.astral.sh/uv/) and PostgreSQL 17.

```bash
uv sync --group airflow
createdb ktm_air
psql -d ktm_air -f sql/001_raw.sql

uv run python ingest/backfill.py --source open_meteo_air
uv run python ingest/backfill.py --source open_meteo_weather
uv run dbt build --project-dir dbt --profiles-dir dbt

uv run python scripts/export_data.py
uv run python ml/forecast.py
uv run streamlit run dashboard/app.py
```

For daily collection: `scripts/start_airflow.sh` (it uses `caffeinate`, so macOS only), then unpause `ktm_air_daily` at http://localhost:8080.
