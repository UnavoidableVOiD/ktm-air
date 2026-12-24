"""Export the dashboard's data to CSV, so the public app needs no database."""
import os
from pathlib import Path

import pandas as pd
import psycopg

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "dashboard" / "published"

EXPORTS = {
    "daily": """
        SELECT observed_date, avg_pm2_5::float8, max_pm2_5::float8, avg_pm10::float8
        FROM analytics.fct_air_daily ORDER BY observed_date
    """,
    "hourly_profile": """
        SELECT EXTRACT(MONTH FROM observed_at AT TIME ZONE 'Asia/Kathmandu')::int AS month,
               EXTRACT(HOUR FROM observed_at AT TIME ZONE 'Asia/Kathmandu')::int AS hour,
               ROUND(AVG(pm2_5)::numeric, 3)::float8 AS pm2_5,
               COUNT(*) AS n
        FROM analytics.stg_air_quality GROUP BY 1, 2 ORDER BY 1, 2
    """,
    "rain": """
        SELECT (observed_at AT TIME ZONE 'Asia/Kathmandu')::date AS observed_date,
               ROUND(SUM(precipitation)::numeric, 2)::float8 AS rain_mm
        FROM analytics.stg_weather GROUP BY 1 ORDER BY 1
    """,
}


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with psycopg.connect(os.getenv("DATABASE_URL", "dbname=ktm_air")) as conn, conn.cursor() as cur:
        for name, sql in EXPORTS.items():
            cur.execute(sql)
            df = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
            df.to_csv(OUTPUT_DIR / f"{name}.csv", index=False)
            print(f"{name}: {len(df)} rows")


if __name__ == "__main__":
    main()
