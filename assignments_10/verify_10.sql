-- Dates with no enrichment.

SELECT wr.date
FROM weather_raw AS wr
LEFT JOIN weather_enriched AS we
ON wr.date = we.date
WHERE we.date IS NULL
ORDER BY wr.date

/* --- Result before transformation

The number of rows the query return is 100 rows

The first date is 2023-01-01

The last date is 2023-04-10

---*/