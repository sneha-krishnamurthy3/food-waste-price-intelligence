-- Star schema for the Food Waste & Price Intelligence dashboard (SQLite).
-- fact_price grain: one row per date x market x commodity variety.
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS fact_price;
DROP TABLE IF EXISTS fact_rainfall;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_market;
DROP TABLE IF EXISTS dim_commodity;

CREATE TABLE dim_date (
    date_id    TEXT PRIMARY KEY,              -- ISO date 'YYYY-MM-DD'
    year       INTEGER NOT NULL,
    quarter    INTEGER NOT NULL,
    month      INTEGER NOT NULL,
    month_name TEXT    NOT NULL,
    day        INTEGER NOT NULL,
    weekday    TEXT    NOT NULL
);

CREATE TABLE dim_market (
    market_id INTEGER PRIMARY KEY,
    state     TEXT NOT NULL,
    district  TEXT NOT NULL,
    market    TEXT NOT NULL,
    UNIQUE (state, district, market)
);

CREATE TABLE dim_commodity (
    commodity_id INTEGER PRIMARY KEY,
    commodity    TEXT NOT NULL,
    variety      TEXT NOT NULL,
    UNIQUE (commodity, variety)
);

CREATE TABLE fact_price (
    date_id         TEXT    NOT NULL REFERENCES dim_date (date_id),
    market_id       INTEGER NOT NULL REFERENCES dim_market (market_id),
    commodity_id    INTEGER NOT NULL REFERENCES dim_commodity (commodity_id),
    min_price       REAL,
    max_price       REAL,
    modal_price     REAL    NOT NULL CHECK (modal_price > 0),
    arrivals_tonnes REAL    CHECK (arrivals_tonnes IS NULL OR arrivals_tonnes >= 0),
    price_outlier   INTEGER NOT NULL DEFAULT 0 CHECK (price_outlier IN (0, 1)),
    PRIMARY KEY (date_id, market_id, commodity_id)
);

CREATE TABLE fact_rainfall (
    date_id     TEXT NOT NULL REFERENCES dim_date (date_id),
    district    TEXT NOT NULL,
    rainfall_mm REAL NOT NULL CHECK (rainfall_mm >= 0),
    PRIMARY KEY (date_id, district)
);

CREATE INDEX idx_fact_price_commodity ON fact_price (commodity_id, date_id);
CREATE INDEX idx_fact_price_market    ON fact_price (market_id, date_id);
CREATE INDEX idx_fact_price_date      ON fact_price (date_id);
CREATE INDEX idx_rain_district_date   ON fact_rainfall (district, date_id);
