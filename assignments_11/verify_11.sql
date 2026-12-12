-- Raw table Summary
SELECT COUNT(*) , MAX(loaded_at) As most_recent_loaded_at
FROM weather_raw

--Results
-- | count | most_recent_loaded_at                     |
-- | ----- | ----------------------------- |
-- | 365   | 2026-12-01 05:10:35.769974+00 |

-- Enriched table summary

SELECT
    COUNT(*) ,
    MAX(enriched_at) AS most_recent_enriched_at,
    ROUND(
        (SELECT COUNT(*)
         FROM weather_enriched
         WHERE good_for_running = TRUE)
        * 100.0 / NULLIF(COUNT(*), 0),
        1
    ) AS good_percentage
FROM weather_enriched;

-- Results

-- | count | most_recent_enriched_at       | good_percentage |
-- | ----- | ----------------------------- | --------------- |
-- | 365   | 2026-12-12 22:24:41.104204+00 | 64.7            |