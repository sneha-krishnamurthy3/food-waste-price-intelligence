-- Analytical views: the "semantic layer" used by the SQL Explorer page and
-- by anyone querying the warehouse directly. Window functions throughout.

-- 1. Daily price and arrivals per commodity x market (average across varieties).
DROP VIEW IF EXISTS v_daily_market_price;
CREATE VIEW v_daily_market_price AS
SELECT f.date_id                       AS date,
       c.commodity,
       m.market,
       m.district,
       ROUND(AVG(f.modal_price), 2)     AS modal_price,
       ROUND(SUM(f.arrivals_tonnes), 2) AS arrivals_tonnes,
       COUNT(*)                        AS n_rows
FROM fact_price f
JOIN dim_commodity c ON c.commodity_id = f.commodity_id
JOIN dim_market    m ON m.market_id    = f.market_id
GROUP BY f.date_id, c.commodity, m.market, m.district;

-- 2. Moving averages, momentum and rolling volatility (window functions).
DROP VIEW IF EXISTS v_price_momentum;
CREATE VIEW v_price_momentum AS
SELECT date, commodity, market, modal_price, arrivals_tonnes,
       ROUND(AVG(modal_price) OVER w7, 2)  AS ma7,
       ROUND(AVG(modal_price) OVER w30, 2) AS ma30,
       LAG(modal_price) OVER (PARTITION BY commodity, market ORDER BY date) AS prev_price,
       ROUND(100.0 * (modal_price - LAG(modal_price) OVER (PARTITION BY commodity, market ORDER BY date))
             / NULLIF(LAG(modal_price) OVER (PARTITION BY commodity, market ORDER BY date), 0), 2) AS pct_change,
       ROUND(SQRT(MAX(AVG(modal_price * modal_price) OVER w30
                     - AVG(modal_price) OVER w30 * AVG(modal_price) OVER w30, 0)), 2) AS volatility_30d
FROM v_daily_market_price
WINDOW w7  AS (PARTITION BY commodity, market ORDER BY date ROWS BETWEEN 6  PRECEDING AND CURRENT ROW),
       w30 AS (PARTITION BY commodity, market ORDER BY date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW);

-- 3. Days that look like a spike or a crash.
DROP VIEW IF EXISTS v_spike_days;
CREATE VIEW v_spike_days AS
SELECT date, commodity, market, modal_price, ma30, pct_change,
       CASE WHEN pct_change >= 25  THEN 'price jump'
            WHEN pct_change <= -25 THEN 'price crash'
            WHEN modal_price > 1.5 * ma30 THEN 'above trend'
       END AS spike_type
FROM v_price_momentum
WHERE pct_change >= 25 OR pct_change <= -25 OR modal_price > 1.5 * ma30;

-- 4. Monthly average price per commodity.
DROP VIEW IF EXISTS v_monthly_price;
CREATE VIEW v_monthly_price AS
SELECT substr(date, 1, 7)          AS month,
       commodity,
       ROUND(AVG(modal_price), 2)  AS avg_modal_price,
       MIN(modal_price)           AS min_price,
       MAX(modal_price)           AS max_price
FROM v_daily_market_price
GROUP BY substr(date, 1, 7), commodity;

-- 5. Seasonal index: month average / commodity annual average.
DROP VIEW IF EXISTS v_seasonal_index;
CREATE VIEW v_seasonal_index AS
WITH m AS (
    SELECT commodity, CAST(substr(month, 6, 2) AS INTEGER) AS month_no, AVG(avg_modal_price) AS avg_price
    FROM v_monthly_price
    GROUP BY commodity, month_no
), a AS (
    SELECT commodity, AVG(avg_price) AS annual_avg FROM m GROUP BY commodity
)
SELECT m.commodity, m.month_no, ROUND(m.avg_price, 2) AS avg_price,
       ROUND(m.avg_price / a.annual_avg, 3) AS seasonal_index
FROM m JOIN a USING (commodity);

-- 6. Cross-market price spread per commodity per day (arbitrage signal).
DROP VIEW IF EXISTS v_market_gap;
CREATE VIEW v_market_gap AS
SELECT date, commodity,
       COUNT(*)                                            AS n_markets,
       MIN(modal_price)                                    AS cheapest_price,
       MAX(modal_price)                                    AS costliest_price,
       ROUND(MAX(modal_price) - MIN(modal_price), 2)       AS spread,
       ROUND(100.0 * (MAX(modal_price) - MIN(modal_price))
             / NULLIF(MIN(modal_price), 0), 1)              AS spread_pct
FROM v_daily_market_price
GROUP BY date, commodity
HAVING COUNT(*) >= 2;

-- 7. Arrival anomaly: z-score against the same calendar month.
DROP VIEW IF EXISTS v_arrival_anomaly;
CREATE VIEW v_arrival_anomaly AS
SELECT date, commodity, market, arrivals_tonnes,
       ROUND(AVG(arrivals_tonnes) OVER month_w, 2) AS month_avg_arrivals,
       ROUND((arrivals_tonnes - AVG(arrivals_tonnes) OVER month_w)
             / NULLIF(SQRT(MAX(AVG(arrivals_tonnes * arrivals_tonnes) OVER month_w
                             - AVG(arrivals_tonnes) OVER month_w * AVG(arrivals_tonnes) OVER month_w, 0)), 0), 2) AS arrival_zscore
FROM v_daily_market_price
WHERE arrivals_tonnes IS NOT NULL
WINDOW month_w AS (PARTITION BY commodity, market, substr(date, 6, 2));
