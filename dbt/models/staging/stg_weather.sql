{{ config(indexes=[{'columns': ['observed_at'], 'unique': True}]) }}

WITH raw_weather AS (
    SELECT
        id,
        payload,
        fetched_at
    FROM {{ source('raw', 'api_responses') }}
    WHERE source = 'open_meteo_weather'
),

unpacked AS (
    SELECT
        (t.ts::timestamp AT TIME ZONE 'Asia/Kathmandu') AS observed_at,
        (r.payload -> 'hourly' -> 'temperature_2m' ->> (t.ord - 1)::int)::double precision AS temperature_2m,
        (r.payload -> 'hourly' -> 'wind_speed_10m' ->> (t.ord - 1)::int)::double precision AS wind_speed_10m,
        (r.payload -> 'hourly' -> 'precipitation'  ->> (t.ord - 1)::int)::double precision AS precipitation,
        r.fetched_at,
        r.id
    FROM raw_weather AS r
    CROSS JOIN LATERAL jsonb_array_elements_text(
        r.payload -> 'hourly' -> 'time'
    ) WITH ORDINALITY AS t(ts, ord)
)

SELECT DISTINCT ON (observed_at)
    observed_at,
    temperature_2m,
    wind_speed_10m,
    precipitation,
    fetched_at
FROM unpacked
ORDER BY observed_at, fetched_at DESC, id DESC
