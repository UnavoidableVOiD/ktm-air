# Kathmandu air and weather tracker

## Problem
Everyone in Kathmandu knows when the air is bad: you just look outside and sigh. Problem is, "today looks kind of apocalyptic" isn't exactly a reliable metric when you want to know if it's actually worse than last week, last year, or just your lungs giving up.

So this is being built to pull hourly air quality and weather data every day and hoard the history to answer two things:

1. Has the air been getting worse (according to the model), or are we just losing our patience faster?
2. Can a model predict tomorrow's PM2.5 better than the classic "idk, probably the same as today"?

**Status:** work in progress. The air quality extractor actually works (a miracle in itself). Storage, dashboard and forecasting are next.

## Flow
    Open-Meteo -> Python (Airflow, daily) -> raw tables -> dbt -> clean tables -> dashboard / forecast

## About the data
Air quality figures come from a model (CAMS, via Open-Meteo), not from sensors in Kathmandu.
Source and attribution: https://open-meteo.com/

## Query timings
| Query | Before | After | What changed |
|---|---|---|---|

## Failures and fixes
| Date | What broke | How I found it | Fix |
|---|---|---|---|
| 2026-12-23 | Deliberate test: ran the backfill with Wi-Fi off | All 3 months failed with a DNS error and were listed at the end; stored data was unchanged | Reran when online; no retry logic yet |

## Run it
_To be written._
