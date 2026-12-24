{{ config(indexes=[{'columns': ['observed_at'], 'unique': True}]) }}

WITH raw_air AS (
    SELECT
        id,
        payload,
        fetched_at
    FROM {{ source('raw', 'api_responses') }}
    WHERE source = 'open_meteo_air'
),

unpacked AS (
    SELECT
        (t.ts::timestamp AT TIME ZONE 'Asia/Kathmandu') AS observed_at,
        (r.payload -> 'hourly' -> 'pm2_5' ->> (t.ord - 1)::int)::double precision AS pm2_5,
        (r.payload -> 'hourly' -> 'pm10'  ->> (t.ord - 1)::int)::double precision AS pm10,
        r.fetched_at,
        r.id
    FROM raw_air AS r
    CROSS JOIN LATERAL jsonb_array_elements_text(
        r.payload -> 'hourly' -> 'time'
    ) WITH ORDINALITY AS t(ts, ord)
)

SELECT DISTINCT ON (observed_at)
    observed_at,
    pm2_5,
    pm10,
    fetched_at
FROM unpacked
ORDER BY observed_at, fetched_at DESC, id DESC
