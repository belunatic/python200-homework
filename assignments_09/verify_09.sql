-- Row count and date range.
SELECT COUNT(*), MIN(date), MAX(date) FROM weather_raw;


-- Result:
-- total_rows | earliest_date | latest_date
--  ----- | ---------- | ---------- |
--  365   | 2023-01-01 | 2023-12-31 |

*/

-- Missing values.
SELECT COUNT(*) 
FROM weather_raw
WHERE date IS NULL
OR temperature_2m_max IS NULL
OR temperature_2m_min IS NULL
OR precipitation_sum IS NULL
OR wind_speed_10m_max IS NULL


-- Result:
--  count |
-- ----- |
-- 0     |

*/

/*
Do your SQL results match your Python results from Step 4?
- Yes they don match
Is the row count exactly what you expected for one year of daily data? Is the latest date what you expected? If either one is different, explain why. Look back at every place in this assignment where you wrote rows to weather_raw.
- Yes I expected the 365 count and the date and the latest date to be 2023-12-13
*/