import argparse
import sys
from datetime import date
from pathlib import Path

import requests

AIR_QUALITY_URL="https://air-quality-api.open-meteo.com/v1/air-quality"
LATITUDE = 27.7172
LONGITUDE = 85.3240
TIMEZONE = "Asia/Kathmandu"
HOURLY_VARS = "pm2_5,pm10"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
TIMEOUT_SECONDS = 30

def parse_args() -> argparse.Namespace : 
    parser = argparse.ArgumentParser(
        description = "Fetch raw Kathmandu Air quality data from Open-Meteo"
    )
    parser.add_argument(
        "--start",
        required = True,
        type = date.fromisoformat,
        help = "Start Date in YYYY-MM-DD format (inclusive)",
    )
    parser.add_argument(
        "--end",
        required = True,
        type = date.fromisoformat,
        help = "End Date in YYYY-MM-DD format (inclusive)",
    )
    args = parser.parse_args()

    if args.start > args.end : 
        parser.error("--start must be on or before --end")

    return args

def fetch_air_quality(start: date, end: date) -> requests.Response:
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "timezone": TIMEZONE,
        "hourly": HOURLY_VARS,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
    }
    response = requests.get(AIR_QUALITY_URL, params=params, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response

def save_raw(response: requests.Response, start: date, end: date) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"open_meteo_air_{start.isoformat()}_{end.isoformat()}.json"
    output_path.write_text(response.text, encoding="utf-8")
    return output_path

def validate_response(payload: dict, start: date, end: date) -> None:
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    expected_rows = ((end - start).days + 1) * 24
    actual_rows = len(times)

    if actual_rows != expected_rows:
        raise ValueError(
            f"Incomplete response for {start.isoformat()} to {end.isoformat()}: "
            f"expected {expected_rows} hourly rows, got {actual_rows}."
        )

    for var in HOURLY_VARS.split(","):
        values = hourly.get(var, [])
        if len(values) != actual_rows:
            raise ValueError(
                f"Length mismatch for '{var}': expected {actual_rows} values, got {len(values)}."
            )
        null_count = sum(1 for v in values if v is None)

        if null_count == actual_rows:
            raise ValueError(f"'{var}' is entirely null for {start} to {end}.")

        if null_count > 0:
            print(
                f"WARNING: {var} has {null_count}/{actual_rows} null values "
                f"({start.isoformat()} to {end.isoformat()}).",
                file=sys.stderr,
            )


def main() -> None:
    args = parse_args()
    response = fetch_air_quality(args.start, args.end)
    output_path = save_raw(response, args.start, args.end)

    payload = response.json()
    validate_response(payload, args.start, args.end)

    row_count = len(payload["hourly"]["time"])
    print(
        f"Saved and verified {row_count} hourly rows to {output_path} "
        f"(grid point: {payload.get('latitude')}, {payload.get('longitude')})"
    )

if __name__ == "__main__":
    main()