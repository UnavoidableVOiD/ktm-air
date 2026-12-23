SELECT
    observed_at,
    pm2_5,
    pm10
FROM {{ ref('stg_air_quality') }}
WHERE pm2_5 < 0
   OR pm10 < 0
   OR (pm2_5 IS NOT NULL AND pm10 IS NOT NULL AND pm2_5 > pm10)
