-- SQL analysis catalog: each block is one business question.
-- The app parses the "-- name:" markers, so the SQL here is what runs in the
-- SQL Explorer page - no queries hidden in Python strings.

-- name: Latest price snapshot
-- description: Most recent modal price and arrivals for every commodity x market.
WITH latest AS (SELECT MAX(date) AS d FROM v_daily_market_price)
SELECT p.commodity, p.market, p.date, p.modal_price, p.arrivals_tonnes
FROM v_daily_market_price p
JOIN latest l ON p.date = l.d
ORDER BY p.commodity, p.modal_price DESC;

-- name: Most volatile markets (last 90 days)
-- description: Rank markets by average 30-day rolling volatility; higher means wilder price swings.
WITH cutoff AS (SELECT date(MAX(date), '-90 days') AS d FROM v_daily_market_price)
SELECT commodity, market,
       COUNT(*)                          AS n_days,
       ROUND(AVG(volatility_30d), 1)      AS avg_volatility,
       ROUND(MIN(modal_price), 0)         AS min_price,
       ROUND(MAX(modal_price), 0)         AS max_price,
       RANK() OVER (ORDER BY AVG(volatility_30d) DESC) AS volatility_rank
FROM v_price_momentum, cutoff
WHERE date >= cutoff.d
GROUP BY commodity, market
HAVING COUNT(*) >= 10
ORDER BY volatility_rank
LIMIT 15;

-- name: Longest price-crash episodes
-- description: Gap-and-islands: consecutive runs of days with a >=10% price drop.
WITH flagged AS (
    SELECT date, commodity, market, pct_change,
           CASE WHEN pct_change <= -10 THEN 1 ELSE 0 END AS crash
    FROM v_price_momentum
    WHERE pct_change IS NOT NULL
), islands AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY commodity, market ORDER BY date)
           - ROW_NUMBER() OVER (PARTITION BY commodity, market, crash ORDER BY date) AS grp
    FROM flagged
)
SELECT commodity, market,
       MIN(date) AS episode_start, MAX(date) AS episode_end,
       COUNT(*) AS days, ROUND(MIN(pct_change), 1) AS worst_day_pct
FROM islands
WHERE crash = 1
GROUP BY commodity, market, grp
HAVING COUNT(*) >= 2
ORDER BY days DESC, worst_day_pct
LIMIT 15;

-- name: Cross-market arbitrage (latest day)
-- description: Biggest price spread between markets for the same commodity on the most recent day.
WITH latest AS (SELECT MAX(date) AS d FROM v_market_gap)
SELECT g.date, g.commodity, g.n_markets, g.cheapest_price, g.costliest_price, g.spread, g.spread_pct
FROM v_market_gap g
JOIN latest l ON g.date = l.d
ORDER BY g.spread_pct DESC;

-- name: Biggest month-on-month price moves
-- description: LAG over monthly averages to find the largest jumps and drops.
WITH m AS (
    SELECT month, commodity, avg_modal_price,
           LAG(avg_modal_price) OVER (PARTITION BY commodity ORDER BY month) AS prev_month_price
    FROM v_monthly_price
)
SELECT month, commodity, avg_modal_price, prev_month_price,
       ROUND(100.0 * (avg_modal_price - prev_month_price) / NULLIF(prev_month_price, 0), 1) AS mom_pct
FROM m
WHERE prev_month_price IS NOT NULL
ORDER BY ABS(100.0 * (avg_modal_price - prev_month_price) / NULLIF(prev_month_price, 0)) DESC
LIMIT 20;

-- name: Seasonal index heatmap
-- description: Conditional aggregation (MAX + CASE) pivots the seasonal index into months as columns. >1 means that month is usually above the annual average.
SELECT commodity,
       MAX(CASE WHEN month_no = 1  THEN seasonal_index END) AS jan,
       MAX(CASE WHEN month_no = 2  THEN seasonal_index END) AS feb,
       MAX(CASE WHEN month_no = 3  THEN seasonal_index END) AS mar,
       MAX(CASE WHEN month_no = 4  THEN seasonal_index END) AS apr,
       MAX(CASE WHEN month_no = 5  THEN seasonal_index END) AS may,
       MAX(CASE WHEN month_no = 6  THEN seasonal_index END) AS jun,
       MAX(CASE WHEN month_no = 7  THEN seasonal_index END) AS jul,
       MAX(CASE WHEN month_no = 8  THEN seasonal_index END) AS aug,
       MAX(CASE WHEN month_no = 9  THEN seasonal_index END) AS sep,
       MAX(CASE WHEN month_no = 10 THEN seasonal_index END) AS oct,
       MAX(CASE WHEN month_no = 11 THEN seasonal_index END) AS nov,
       MAX(CASE WHEN month_no = 12 THEN seasonal_index END) AS dec
FROM v_seasonal_index
GROUP BY commodity;

-- name: Arrival anomalies
-- description: Days where arrivals were 2+ standard deviations from the same month's normal.
SELECT date, commodity, market, arrivals_tonnes, month_avg_arrivals, arrival_zscore
FROM v_arrival_anomaly
WHERE ABS(arrival_zscore) >= 2
ORDER BY ABS(arrival_zscore) DESC
LIMIT 20;

-- name: Price vs arrivals correlation
-- description: Pearson correlation per commodity computed with plain aggregates (SQLite has no CORR function).
WITH x AS (
    SELECT commodity, COUNT(*) AS n,
           SUM(modal_price) AS sx, SUM(arrivals_tonnes) AS sy,
           SUM(modal_price * arrivals_tonnes) AS sxy,
           SUM(modal_price * modal_price) AS sxx,
           SUM(arrivals_tonnes * arrivals_tonnes) AS syy
    FROM v_daily_market_price
    WHERE arrivals_tonnes IS NOT NULL
    GROUP BY commodity
)
SELECT commodity, n,
       ROUND((n * sxy - sx * sy) / NULLIF(SQRT((n * sxx - sx * sx) * (n * syy - sy * sy)), 0), 3) AS corr_price_arrivals
FROM x;

-- name: Top gainers and losers (last 30 days)
-- description: ROW_NUMBER walks each series backwards so day 1 and day 31 can be compared without a self-join.
WITH series AS (
    SELECT commodity, market, date, modal_price,
           ROW_NUMBER() OVER (PARTITION BY commodity, market ORDER BY date DESC) AS rn
    FROM v_daily_market_price
), recent AS (
    SELECT commodity, market,
           MAX(CASE WHEN rn = 1  THEN modal_price END) AS latest_price,
           MAX(CASE WHEN rn = 31 THEN modal_price END) AS price_30d_ago
    FROM series
    WHERE rn <= 31
    GROUP BY commodity, market
)
SELECT commodity, market, latest_price, price_30d_ago,
       ROUND(100.0 * (latest_price - price_30d_ago) / NULLIF(price_30d_ago, 0), 1) AS change_pct
FROM recent
WHERE price_30d_ago IS NOT NULL
ORDER BY change_pct DESC
LIMIT 10;

-- name: Data-quality audit
-- description: Warehouse-level checks: duplicate keys, impossible prices, missing arrivals, orphans.
SELECT 'duplicate fact keys' AS check_name, COUNT(*) AS issues FROM (
    SELECT date_id, market_id, commodity_id FROM fact_price GROUP BY 1, 2, 3 HAVING COUNT(*) > 1
)
UNION ALL
SELECT 'min > max price', COUNT(*) FROM fact_price WHERE min_price > max_price
UNION ALL
SELECT 'non-positive price', COUNT(*) FROM fact_price WHERE modal_price <= 0 OR min_price < 0 OR max_price < 0
UNION ALL
SELECT 'missing arrivals', COUNT(*) FROM fact_price WHERE arrivals_tonnes IS NULL
UNION ALL
SELECT 'orphan market rows', COUNT(*) FROM fact_price f
    LEFT JOIN dim_market m USING (market_id) WHERE m.market_id IS NULL
UNION ALL
SELECT 'orphan commodity rows', COUNT(*) FROM fact_price f
    LEFT JOIN dim_commodity c USING (commodity_id) WHERE c.commodity_id IS NULL;

-- name: Arrival surges with falling prices
-- description: Days when arrivals were well above the seasonal normal while the price dropped - the classic surplus warning pattern.
SELECT a.date, a.commodity, a.market,
       ROUND(a.arrivals_tonnes, 1) AS arrivals_tonnes,
       ROUND(a.arrival_zscore, 2)  AS arrivals_vs_normal_z,
       ROUND(p.pct_change, 1)      AS price_change_pct,
       ROUND(p.modal_price, 0)     AS modal_price
FROM v_arrival_anomaly a
JOIN v_price_momentum p
  ON p.date = a.date AND p.commodity = a.commodity AND p.market = a.market
WHERE a.arrival_zscore >= 1.5
  AND p.pct_change <= -3
ORDER BY a.arrival_zscore DESC, p.pct_change
LIMIT 25;

-- name: Arrivals coverage by year
-- description: How many price rows carry arrival quantities each year (arrivals come from the CEDA AGMARKNET mirror and end on 30 Oct 2025).
SELECT substr(f.date_id, 1, 4) AS year,
       COUNT(*) AS price_rows,
       SUM(CASE WHEN f.arrivals_tonnes IS NOT NULL THEN 1 ELSE 0 END) AS rows_with_arrivals,
       ROUND(100.0 * SUM(CASE WHEN f.arrivals_tonnes IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 1) AS arrivals_pct
FROM fact_price f
GROUP BY substr(f.date_id, 1, 4)
ORDER BY year;
