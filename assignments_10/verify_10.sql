-- Query 1
-- Dates with no enrichment.

SELECT wr.date
FROM weather_raw AS wr
LEFT JOIN weather_enriched AS we
ON wr.date = we.date
WHERE we.date IS NULL
ORDER BY wr.date

/* --- Result before transformation

-- The number of rows the query return is 100 rows

-- The first date is 2023-01-01

-- The last date is 2023-04-10

---*/

/* --- Result after transformation

-- The number of rows the query return is 0 row

-- No dates returned

---*/

-- Query 2
-- Good vs. not good

SELECT good_for_running, COUNT(*) AS total
FROM weather_enriched
GROUP BY good_for_running

/*
-- Result are 

-- | good_for_running | total |
-- | ---------------- | ----- |
-- | false            | 129   |
-- | true             | 236   |

*/

/*
How did the result of Query 1 change between the two runs? What does that tell you about the incremental processing in Step 1?

- The result went from having dates that were not enriched to none. This shows that we only process new data and anything that already been process do not need to be ran again. Saving resources and cost
*/

/*
Does the result of Query 2 match the good-day count your Python code printed in Step 5?
- Yes it does match the count
*/