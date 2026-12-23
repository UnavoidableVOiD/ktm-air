import argparse
import calendar
import sys
import time
from datetime import date, timedelta
from pathlib import Path

from extract import SOURCES, fetch_source, save_raw, validate_response
from load import load_raw_response

DEFAULT_START = date(2022, 8, 5)
SLEEP_SECONDS = 1.0


def split_into_months(start: date, end: date) -> list[tuple[date, date]]:
    if start > end:
        raise ValueError("start must be on or before end")

    chunks: list[tuple[date, date]] = []
    current = start

    while current <= end:
        last_day = calendar.monthrange(current.year, current.month)[1]
        month_end = date(current.year, current.month, last_day)
        chunks.append((current, min(month_end, end)))
        current = month_end + timedelta(days=1)

    return chunks


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Backfill Kathmandu Open-Meteo data month by month."
    )
    parser.add_argument(
        "--source",
        choices=SOURCES.keys(),
        default="open_meteo_air",
        help="Which Open-Meteo source to backfill (default: open_meteo_air).",
    )
    parser.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_START,
        help="Start date in YYYY-MM-DD format (default: 2022-08-05).",
    )
    parser.add_argument(
        "--end",
        type=date.fromisoformat,
        default=date.today() - timedelta(days=1),
        help="End date in YYYY-MM-DD format (default: yesterday).",
    )
    args = parser.parse_args()

    if args.start > args.end:
        parser.error("--start must be on or before --end")
    # Today and later are partly or wholly forecasts, so they are not history.
    if args.end >= date.today():
        parser.error("--end must be before today")

    return args


def backfill_month(source: str, chunk_start: date, chunk_end: date) -> Path:
    response = fetch_source(source, chunk_start, chunk_end)
    raw_path = save_raw(response, source, chunk_start, chunk_end)
    validate_response(response.json(), source, chunk_start, chunk_end)
    load_raw_response(raw_path, source, chunk_start, chunk_end)
    return raw_path


def main() -> None:
    args = parse_args()
    chunks = split_into_months(args.start, args.end)
    failed: list[tuple[date, date, str]] = []

    print(
        f"Starting backfill for {args.source}: {len(chunks)} chunks "
        f"({args.start.isoformat()} to {args.end.isoformat()})"
    )

    for i, (chunk_start, chunk_end) in enumerate(chunks, start=1):
        label = f"{chunk_start.isoformat()}..{chunk_end.isoformat()}"
        try:
            raw_path = backfill_month(args.source, chunk_start, chunk_end)
            print(f"[{i}/{len(chunks)}] OK   {label} -> {raw_path}")
        except Exception as exc:
            print(f"[{i}/{len(chunks)}] FAIL {label}: {exc}", file=sys.stderr)
            failed.append((chunk_start, chunk_end, str(exc)))

        if i < len(chunks):
            time.sleep(SLEEP_SECONDS)

    if failed:
        print("\nFailed months:", file=sys.stderr)
        for chunk_start, chunk_end, error in failed:
            print(
                f"  - {chunk_start.isoformat()}..{chunk_end.isoformat()}: {error}",
                file=sys.stderr,
            )
        sys.exit(1)

    print(f"\nBackfill complete for {args.source}: all {len(chunks)} chunks loaded.")


if __name__ == "__main__":
    main()
