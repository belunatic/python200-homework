-- Row count and date range.
SELECT COUNT(*), MIN(date), MAX(date) FROM weather_raw;

-- Missing values.
SELECT COUNT(*) 
FROM weather_raw
WHERE date IS NULL
OR temperature_2m_max IS NULL
OR temperature_2m_min IS NULL
OR precipitation_sum IS NULL
OR wind_speed_10m_max IS NULL