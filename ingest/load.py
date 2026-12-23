import argparse
import json
import os
from datetime import date
from pathlib import Path

import psycopg

DEFAULT_DATABASE_URL = "dbname=ktm_air"

UPSERT_SQL = """
INSERT INTO raw.api_responses (source, start_date, end_date, payload, fetched_at)
VALUES (%s, %s, %s, %s::jsonb, NOW())
ON CONFLICT (source, start_date, end_date)
DO UPDATE SET
    payload = EXCLUDED.payload,
    fetched_at = NOW();
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Load a raw JSON API response into raw.api_responses."
    )
    parser.add_argument(
        "--file",
        required=True,
        type=Path,
        help="Path to the saved raw JSON file.",
    )
    parser.add_argument(
        "--source",
        required=True,
        help="Source identifier (e.g., open_meteo_air).",
    )
    parser.add_argument(
        "--start",
        required=True,
        type=date.fromisoformat,
        help="Start date in YYYY-MM-DD format (inclusive).",
    )
    parser.add_argument(
        "--end",
        required=True,
        type=date.fromisoformat,
        help="End date in YYYY-MM-DD format (inclusive).",
    )
    args = parser.parse_args()

    if not args.file.is_file():
        parser.error(f"File not found: {args.file}")
    if args.start > args.end:
        parser.error("--start must be on or before --end")

    return args


def check_dates(payload_text: str, start: date, end: date) -> None:
    times = json.loads(payload_text).get("hourly", {}).get("time", [])
    if not times:
        raise ValueError("Payload has no hourly timestamps.")

    # Timestamps look like 2026-12-01T00:00, so the first 10 characters are the date.
    first = date.fromisoformat(times[0][:10])
    last = date.fromisoformat(times[-1][:10])
    if (first, last) != (start, end):
        raise ValueError(
            f"File covers {first} to {last}, but you asked to load it as {start} to {end}."
        )


def load_raw_response(
    file_path: Path, source: str, start: date, end: date
) -> None:
    payload_text = file_path.read_text(encoding="utf-8")
    check_dates(payload_text, start, end)
    database_url = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)

    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                UPSERT_SQL,
                (source, start, end, payload_text),
            )


def main() -> None:
    args = parse_args()
    load_raw_response(args.file, args.source, args.start, args.end)
    print(
        f"Loaded {args.file} into raw.api_responses "
        f"(source={args.source}, range={args.start.isoformat()}..{args.end.isoformat()})"
    )


if __name__ == "__main__":
    main()
