"""Time the dashboard's queries with EXPLAIN ANALYZE.

Usage: uv run python scripts/time_queries.py before
Each query runs once to warm the cache, then 7 times. The median is reported,
and the full plan of the last run is saved to docs/plans_<label>.txt.
"""
import os
import statistics
import sys
from pathlib import Path

import psycopg

QUERIES = {
    "Daily averages": """
        SELECT observed_date, avg_pm2_5, max_pm2_5, avg_pm10
        FROM analytics.fct_air_daily ORDER BY observed_date
    """,
    "Hour-of-day profile": """
        SELECT EXTRACT(MONTH FROM observed_at AT TIME ZONE 'Asia/Kathmandu') AS month,
               EXTRACT(HOUR FROM observed_at AT TIME ZONE 'Asia/Kathmandu') AS hour,
               AVG(pm2_5), COUNT(*)
        FROM analytics.stg_air_quality GROUP BY 1, 2
    """,
    "Daily rainfall": """
        SELECT (observed_at AT TIME ZONE 'Asia/Kathmandu')::date, SUM(precipitation)
        FROM analytics.stg_weather GROUP BY 1
    """,
    "Last 7 days, hourly": """
        SELECT observed_at, pm2_5 FROM analytics.stg_air_quality
        WHERE observed_at >= TIMESTAMPTZ '2026-12-17 00:00+05:45'
        ORDER BY observed_at
    """,
}


def main() -> None:
    label = sys.argv[1]
    plans = []
    with psycopg.connect(os.getenv("DATABASE_URL", "dbname=ktm_air")) as conn:
        for name, sql in QUERIES.items():
            conn.execute(sql).fetchall()  # warm the cache
            times = []
            for _ in range(7):
                row = conn.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}").fetchone()
                times.append(row[0][0]["Execution Time"])
            pages = row[0][0]["Plan"]["Shared Hit Blocks"] + row[0][0]["Plan"]["Shared Read Blocks"]
            text = conn.execute(f"EXPLAIN (ANALYZE, BUFFERS) {sql}").fetchall()
            plans.append(f"== {name}\n" + "\n".join(line for (line,) in text))
            print(f"{name}: median {statistics.median(times):.2f} ms, {pages} pages")
    out = Path(__file__).resolve().parent.parent / "docs" / f"plans_{label}.txt"
    out.write_text("\n\n".join(plans) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
