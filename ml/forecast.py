"""Forecast the next day's average PM2.5 and compare with "same as today".

Features use only what is known at the end of day t; the target is day t + 1.
The model is chosen by cross-validation on older data, then scored once on the
most recent 365 days. No random splits: the past never learns from the future.
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

OUTPUT = Path(__file__).resolve().parent.parent / "dashboard" / "published" / "forecast.json"
TEST_DAYS = 365
LIMIT = 40  # Nepal's 24-hour PM2.5 standard

SQL = """
    WITH weather AS (
        SELECT (observed_at AT TIME ZONE 'Asia/Kathmandu')::date AS observed_date,
               AVG(temperature_2m) AS temp, AVG(wind_speed_10m) AS wind,
               SUM(precipitation) AS rain
        FROM analytics.stg_weather
        GROUP BY 1
    )
    SELECT a.observed_date, a.avg_pm2_5::float8 AS pm, a.max_pm2_5::float8 AS pm_max,
           w.temp, w.wind, w.rain
    FROM analytics.fct_air_daily a
    JOIN weather w USING (observed_date)
    WHERE a.hours_count = 24
    ORDER BY 1
"""


def load_days() -> pd.DataFrame:
    with psycopg.connect(os.getenv("DATABASE_URL", "dbname=ktm_air")) as conn, conn.cursor() as cur:
        cur.execute(SQL)
        df = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    df["observed_date"] = pd.to_datetime(df["observed_date"])
    # One row per calendar day, so "yesterday" never silently means an older day.
    return df.set_index("observed_date").asfreq("D")


def build_features(days: pd.DataFrame) -> pd.DataFrame:
    x = days[["pm", "pm_max", "temp", "wind", "rain"]].copy()
    x["pm_yesterday"] = days["pm"].shift(1)
    x["pm_week"] = days["pm"].rolling(7).mean()
    angle = 2 * np.pi * (days.index + pd.Timedelta(days=1)).day_of_year / 365.25
    x["season_sin"] = np.sin(angle)
    x["season_cos"] = np.cos(angle)
    return x


def scores(actual: pd.Series, predicted: np.ndarray) -> dict[str, float]:
    error = actual.to_numpy() - predicted
    return {
        "mae": round(float(np.abs(error).mean()), 2),
        "rmse": round(float(np.sqrt((error**2).mean())), 2),
        "limit_accuracy": round(float(((actual > LIMIT).to_numpy() == (predicted > LIMIT)).mean() * 100), 1),
    }


def main() -> None:
    days = load_days()
    x = build_features(days)
    # The model learns the change from today, which is what the baseline misses.
    change = days["pm"].shift(-1) - days["pm"]

    known = x.notna().all(axis=1) & change.notna()
    x_known, y_known = x[known], change[known]
    x_train, y_train = x_known.iloc[:-TEST_DAYS], y_known.iloc[:-TEST_DAYS]
    x_test, y_test = x_known.iloc[-TEST_DAYS:], y_known.iloc[-TEST_DAYS:]

    candidates = {
        "Ridge regression": make_pipeline(StandardScaler(), Ridge(alpha=10.0)),
        "Random forest": RandomForestRegressor(n_estimators=300, min_samples_leaf=10, random_state=42),
    }
    cv = TimeSeriesSplit(n_splits=4)
    cv_mae = {
        name: -cross_val_score(model, x_train, y_train, cv=cv, scoring="neg_mean_absolute_error").mean()
        for name, model in candidates.items()
    }
    name = min(cv_mae, key=cv_mae.get)
    model = candidates[name].fit(x_train, y_train)

    today_pm = x_test["pm"]
    actual = today_pm + y_test
    predicted = today_pm.to_numpy() + model.predict(x_test)

    # For the live forecast, learn from every day whose outcome is known.
    model.fit(x_known, y_known)
    latest = x[x.notna().all(axis=1)].iloc[[-1]]
    forecast = float(latest["pm"].iloc[0] + model.predict(latest)[0])

    result = {
        "model": name,
        "cv_mae": {k: round(float(v), 2) for k, v in cv_mae.items()},
        "data_up_to": latest.index[0].date().isoformat(),
        "forecast_for": (latest.index[0] + pd.Timedelta(days=1)).date().isoformat(),
        "forecast_pm2_5": round(max(forecast, 0.0), 1),
        "test_from": (x_test.index[0] + pd.Timedelta(days=1)).date().isoformat(),
        "test_to": (x_test.index[-1] + pd.Timedelta(days=1)).date().isoformat(),
        "test_days": len(x_test),
        "model_scores": scores(actual, predicted),
        "baseline_scores": scores(actual, today_pm.to_numpy()),
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
