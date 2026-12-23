SELECT
    observed_at,
    wind_speed_10m,
    precipitation
FROM {{ ref('stg_weather') }}
WHERE wind_speed_10m < 0
   OR precipitation < 0
