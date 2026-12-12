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

/*
Look at the most recent loaded_at and enriched_at timestamps. Are they from the pipeline run you just finished? Explain why or why not. Hint: reread what DEFAULT now() does in the Week 9 tables lesson. 

- The most enriched_at is from the current time I am typing now; because I was recently experiment on the data I had to delete some record to make sure my results are inline with the assignment. Therefore my most recent_loaded_at is from awhile back but my my_recent_enriched_at is for the current time.

Then think about which dates your transform task skipped on this run.

- If to keep track with the assignments, the date skipped where 365 due to the increment processing.

*/

/*
Is your percentage of good days for running what you expected for your city? Explain your answer in one or two sentences.

- Yes, it is inline with what I expected as my city is most sunny, calm and weather is good for running. The perks of living in South California