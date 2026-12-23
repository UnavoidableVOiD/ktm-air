WITH hourly AS (
    SELECT
        observed_at,
        pm2_5,
        pm10
    FROM {{ ref('stg_air_quality') }}
)

SELECT
    (observed_at AT TIME ZONE 'Asia/Kathmandu')::date AS observed_date,
    COUNT(*)                                          AS hours_count,
    ROUND(AVG(pm2_5)::numeric, 2)                     AS avg_pm2_5,
    ROUND(MAX(pm2_5)::numeric, 2)                     AS max_pm2_5,
    ROUND(AVG(pm10)::numeric, 2)                      AS avg_pm10
FROM hourly
GROUP BY 1
ORDER BY 1
