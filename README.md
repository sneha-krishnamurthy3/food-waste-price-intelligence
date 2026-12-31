# Food Waste and Price Intelligence
**An AI-Assisted Agricultural Market Analysis and Early Warning System (Karnataka, India)**

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://food-waste-and-price-intelligence.streamlit.app)

**▶️ Live demo:** https://food-waste-and-price-intelligence.streamlit.app

Dayananda Sagar University · School of Engineering · Dept. of Computer Science & Technology
Presented by **Sneha K (ENG23CT0020)** · Under the guidance of **Prof. Sayed Faizan**, Assistant Professor

> ⚠️ This system estimates **potential surplus / wastage risk** from market indicators. It does **not** measure actual food waste.

## 1. Problem statement
Perishable vegetables (tomato, onion, potato…) regularly go through gluts: arrivals spike, prices crash, and produce is dumped or left unharvested. Price dashboards show *what* happened; they rarely warn *where and when* a surplus is building, or quantify instability across markets.

## 2. Objectives & novelty
| Module | What it adds beyond a price dashboard |
|---|---|
| Surplus-risk detection | Seasonally-adjusted arrival anomalies × falling/depressed prices → alert |
| Volatility intelligence | Daily/weekly/monthly change, 30-day volatility, cross-market volatility |
| Seasonality & weather | Seasonal indices, rainfall correlations, heavy-rain disruption weeks |
| Transparent risk ranking | Configurable weighted score with per-factor breakdown + explanation text + historical back-check |
| Market intelligence | Latest cross-market price gaps, better selling opportunities, evidence-based recommendations |
| Forecasting | 7/30-day forecasts, chronological hold-out, MAE/RMSE/MAPE vs naive baselines, intervals |

## Literature survey
| Paper | Method | Gap addressed by this project |
|---|---|---|
| Yeasin et al. (2024), *Understanding Price Volatility and Seasonality in Agricultural Commodities in India* | Fixed-effects models, monthly prices 2010–2022, arrivals & rainfall | No integrated early-warning dashboard for surplus risk |
| Manogna et al. (2025), *Enhancing Agricultural Commodity Price Forecasting with Deep Learning* | Statistical vs ML vs DL on daily wholesale prices, 23 commodities | Forecasting only; no surplus-risk identification or recommendations |
| Mahajan et al. (2026), *Forecasting Agricultural Commodity Prices Using Machine Learning Models* | ML forecasting on AGMARKNET mandi data, 9 commodities, Maharashtra | No arrival anomalies, rainfall or wastage-risk indicators |

**Research gap:** one platform combining price analysis, arrival anomaly detection, seasonal & weather analysis, forecasting and a transparent potential surplus-risk indicator.

## 3. Data sources
| Source | Content | Access | Licence / reuse |
|---|---|---|---|
| AGMARKNET – https://agmarknet.gov.in | Daily min/max/modal price (₹/quintal) and arrivals (tonnes) by market | Manual CSV/Excel export from the price/arrival reports | Govt. of India public portal – verify terms before redistribution |
| data.gov.in – [Current daily mandi prices](https://www.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi) | Latest-day AGMARKNET prices (API resource `9ef84268-d588-465a-a308-a864a43d0070`) | Free API key; `src/data_collection.fetch_datagov_prices` | Government Open Data Licence – India (GODL) |
| CEDA AGMARKNET mirror – https://agmarknet.ceda.ashoka.edu.in | Daily district-level wholesale arrivals (tonnes) | Public API (`/api/quantities`); `scripts/fetch_ceda_arrivals.py` | CEDA (Ashoka University) mirror of AGMARKNET data |
| IMD – https://mausam.imd.gov.in | District daily/weekly rainfall (mm) | CSV download / request | Check IMD data policy |
| e-NAM – https://enam.gov.in | Trade data | Where accessible | Check portal terms |
| DES – https://desagri.gov.in | Production statistics | Reports | Govt. publication |

### Included real data (downloaded 23–28 Dec 2026)
- `data/raw/agmarknet_datagov_karnataka_prices.csv.gz` - **877,163 cleaned Karnataka mandi price rows** (2020-01-01 → 2026-12-27, 358 markets, 121 commodities: fruits, vegetables, cereals, pulses, spices, oil seeds and dry fruits; 1,007,774 raw rows) from data.gov.in resource `35985678-…` (GODL), committed gzipped (8.1 MB). This resource has **prices only, no arrivals**.
- `data/raw/agmarknet_karnataka_arrivals_daily.csv.gz` - **554,325 daily district arrivals** (29 districts, 113 commodities, 2020-01-01 → 2025-10-30) from the CEDA AGMARKNET mirror, committed gzipped (~2.1 MB). District totals, merged into `arrivals_tonnes` at load time (split evenly across the district's markets). About **66%** of cleaned price rows carry arrivals (Vegetables ~71%, Fruits ~62%, Cereals & Others ~58%); the arrival-anomaly component works wherever arrivals exist (2020 – Oct 2025).
- `data/raw/rainfall_karnataka_openmeteo.csv` - real daily rainfall for 31 district HQs (Open-Meteo ERA5, CC BY 4.0).

### Refreshing the real data
1. **Prices (AGMARKNET via data.gov.in):** the history is fetched with `python -m scripts.fetch_datagov_history` (reads `DATA_GOV_IN_API_KEY` from `.env`; resumable - each commodity is checkpointed). Register free at https://www.data.gov.in → My Account → API key if you need a key. The script keeps 2020 onwards → `data/raw/agmarknet_datagov_karnataka_prices.csv.gz`. This resource contains **prices only**.
2. **Arrivals (CEDA AGMARKNET mirror):** `python -m scripts.fetch_ceda_arrivals` pulls daily district-level arrivals (tonnes) for every district × commodity pair from https://agmarknet.ceda.ashoka.edu.in/api/quantities (resumable, one call per pair → `data/raw/agmarknet_karnataka_arrivals_daily.csv.gz`). The mirror's arrivals currently end on 30 Oct 2025 and do not cover Bengaluru South or Vijayanagara; from Nov 2025 onward the app has prices only, so the arrival-anomaly component is skipped (weights re-normalised) for those dates. Any file with `arrival` in its name placed in `data/raw/` (columns `date, district, commodity, arrivals_tonnes`) is merged into `arrivals_tonnes` at load time.
3. **Rainfall:** `data/raw/rainfall_karnataka_openmeteo.csv` is **already included**: real daily rainfall for all 31 Karnataka district HQs, 1 Jan 2022 – 15 Nov 2026, downloaded 22 Nov 2026 with `python -m scripts.fetch_rainfall` from the Open-Meteo historical archive (ERA5 reanalysis, CC BY 4.0) because the IMD gridded-data server did not respond. IMD district rainfall files (columns `date, district, rainfall_mm`, filename containing `rain`) can be dropped into `data/raw/` instead.
4. Run the app - it loads `data/raw` automatically (the labelled sample is used only when `data/raw` has no price files).

District names are standardised (e.g. Bangalore → Bengaluru Urban, Belgaum → Belagavi, Hubli → Dharwad) so rainfall joins to markets.

**Included sample data** (`data/sample/SYNTHETIC_*.csv`) is **synthetic**, generated by `generate_sample_data()` with seed 42 for 6 Karnataka markets × 7 commodities, 2023–2025. Every row has `source = SYNTHETIC_SAMPLE` and every page shows a warning banner when it is used. It is only a fallback for tests and for a fresh clone without real data; any numbers it produces are **not findings about real markets**. The real files included in `data/raw` are documented in `data/raw/SOURCES.md`.

### Canonical schema
`date, state, district, market, commodity, variety, min_price, max_price, modal_price (₹/quintal), arrivals_tonnes (t), source`; rainfall: `date, district, rainfall_mm, source`; arrivals: `date, district, commodity, arrivals_tonnes, source` (district total per day, split evenly across the district's markets when merged). AGMARKNET headers (e.g. `Price Date`, `Market Name`, `Modal Price (Rs./Quintal)`, `Arrivals (Tonnes)`) are mapped automatically.

## 4. Architecture
```
data/raw (real CSV) ─┐
upload / API ────────┼─► data_collection ─► preprocessing ─► statistical_analysis / eda
data/sample (synth) ─┘                                       ├─► risk_scoring ─► insights
                                                             └─► forecasting
                                     Streamlit (app.py + pages/*) ◄── visualisations
```
| File | Role |
|---|---|
| `src/data_collection.py` | CSV import with header mapping, data.gov.in API, labelled synthetic generator |
| `src/preprocessing.py` | Cleaning, name standardisation, imputation, dedup, outlier *flagging*, daily series |
| `src/statistical_analysis.py` | Mean/median/std/CV, % changes, moving averages, arrival z-scores, seasonal index, correlations, anomaly detection |
| `src/eda.py` | Tidy tables for trends, market arrivals, price–arrival and rainfall joins |
| `src/risk_scoring.py` | Risk components, score, categories, explanations, validation |
| `src/forecasting.py` | Baselines, Holt-Winters, Gradient Boosting, evaluation, intervals |
| `src/insights.py` | Threshold-based insights and recommendations |
| `sql/01_schema.sql` | Star schema DDL: `dim_date`, `dim_market`, `dim_commodity`, `fact_price`, `fact_rainfall` |
| `sql/02_views.sql` | Analytical views: momentum, spike days, seasonality, market gaps, arrival anomalies |
| `sql/03_analysis.sql` | Named business-question queries (parsed by the SQL Explorer page) |
| `src/sql_store.py` | Builds the SQLite warehouse and executes the SQL catalog |
| `src/produce.py` | Commodity sections (Vegetables / Fruits / Cereals & Others, from AGMARKNET's official groups) and the shared tabbed section page |
| `src/sections.py` | The tab content: Dashboard, Commodity Intelligence, Surplus & Wastage Risk, Price Forecasting, Weather & Seasonality, Market Comparison, Insights, Data & Quality, SQL Explorer, About |
| `pages/*.py` | 4 top-level pages: Overview · Vegetables · Fruits · Cereals & Others |
| `scripts/` | Real-data downloaders (data.gov.in prices, CEDA arrivals, rainfall) |

## 5. Methodology
**Cleaning**: parse dates/numbers; standardise names (`config.COMMODITY_ALIASES`, `MARKET_ALIASES`); impute missing modal price only from that row's min/max midpoint (flagged `modal_imputed`); drop non-positive prices and exact duplicates (date × market × commodity × variety); set negative arrivals to missing; flag (not delete) outliers where |price − rolling 31-day median| > 5 × robust MAD. A cleaning report is shown on *Data & Quality*.

**Statistics**: mean, median, std, CV = std/mean; daily/weekly/monthly % change; 7- and 30-day moving averages; 30-day volatility of log returns; arrival z-score vs same calendar month; seasonal index = month mean / annual mean; Spearman correlations (weekly) between price, arrivals, rainfall (incl. lagged rain) and next-week price change.

**Anomaly detection**: Isolation Forest (contamination 3%) on [arrival z, 7-day price change, 30-day volatility], compared with a simple |z|>3 rule. Isolation Forest is justified because surplus episodes are *combinations* of moderate signals that single-variable thresholds miss; the page reports where both agree.

### Risk-scoring formula (all components 0–1)
```
arrival_anomaly = clip((A14 / Ā_month − 1) / 0.8, 0, 1)        A14 = 14-day mean arrivals, Ā_month = calendar-month mean
price_decline   = √( clip(−ΔP14/0.30,0,1) · clip(−G90/0.30,0,1) )  ΔP14 = 14-day % change, G90 = gap to 90-day median
volatility      = percentile rank of 30-day std of daily log returns (within the series' own history)
seasonal        = share of past years in which next month's mean price was ≥3% lower
weather         = clip(z(R14)/3, 0, 1)                           R14 = 14-day district rainfall, z vs same month
score = Σ wᵢcᵢ / Σ wᵢ (available components only)
default w: arrivals .35, price .30, volatility .15, seasonal .10, weather .10  (editable in sidebar)
Low < 0.33 ≤ Moderate < 0.60 ≤ High
```
**Validation** (`risk_scoring.validate`): for each category, the mean over the next 14 days of (price vs trailing 90-day median) and (arrivals vs seasonal normal), plus the next-30-day price change. A useful proxy shows High/Moderate days followed by *lower relative prices and higher arrivals* than Low days. Prices usually rebound within ~30 days (mean reversion), so the score is a short-term warning.

**Forecasting**: daily series (gaps ≤7 days interpolated). Last 30 days held out chronologically (no leakage). Models: Naive, Seasonal-naive (7-day) baselines; Holt-Winters ETS (log, damped additive trend, weekly season); Gradient Boosting on lags 1–28 + day-of-year terms (recursive). Metrics: MAE, RMSE, MAPE and skill vs best baseline. The lowest-MAE model is refit on all data; 95% intervals are approximate, from hold-out errors widening with √h. Requires ≥120 observations.

**SQL layer**: `src/sql_store.py` loads the cleaned data into a SQLite star schema (`sql/01_schema.sql`) and creates analytical views (`sql/02_views.sql`) with window functions (moving averages, rolling volatility, arrival z-scores). `sql/03_analysis.sql` holds the business questions shown on the SQL Explorer page: gap-and-islands crash episodes, cross-market spreads, `LAG` month-on-month moves, conditional-aggregation seasonality pivots and aggregate-only Pearson correlations. The warehouse is saved once to `data/processed/app_cache/warehouse.sqlite` and reused, so any query can be inspected in the page's playground without rebuilding it.

## 6. Installation & running (beginner steps)
1. Install Python 3.10+ from python.org.
2. Open a terminal in this folder.
3. Create and activate a virtual environment:
   - macOS/Linux: `python3 -m venv .venv && source .venv/bin/activate`
   - Windows: `python -m venv .venv` then `.venv\Scripts\activate`
4. `pip install -r requirements.txt`
5. `streamlit run app.py` → the browser opens at http://localhost:8501.
6. The app loads `data/raw` automatically (the labelled synthetic sample is used only when no real price files exist).
7. Live data: get a free key at data.gov.in → My Account → API key, paste it into the sidebar's **Live data from data.gov.in** panel and click **Fetch latest snapshot** - the app pulls the latest Karnataka mandi prices, saves a dated snapshot into `data/raw/` and reloads. AGMARKNET publishes once a day, so this is the latest available data, not tick-by-tick quotes.
8. Automatic daily refresh: add `DATA_GOV_IN_API_KEY` as a GitHub Actions secret (Settings → Secrets and variables → Actions). `.github/workflows/refresh-data.yml` then fetches a snapshot every morning and commits it, so history keeps growing without you running anything.

### Performance & caching
The full data set (~880k cleaned price rows, ~2.9M daily risk-component rows) is cached so the app stays responsive:
- `src/state.py` keeps the cleaned data and the risk-component table in memory (keyed by a content fingerprint of the raw files) and on disk in `data/processed/app_cache/` (Parquet). A cold start reads that cache in under a second; when a raw data file changes, the fingerprint changes and the cache rebuilds automatically.
- The committed cache stores repeated text columns as categoricals and numbers as float32 (about 40 MB on disk instead of ~160 MB, and much smaller in RAM). It is **prebuilt and committed** so Streamlit Community Cloud does not have to run the memory-heavy cleaning/scoring build on first load.
- `python -m scripts.build_cache --sql` regenerates the Parquet cache, the SQLite warehouse and its gzipped copy (`warehouse.sqlite.gz`, ~36 MB) after a data refresh. The app restores the compressed warehouse in about 2 s instead of building it in memory.
- The SQLite warehouse behind SQL Explorer is a star schema (`sql/01_schema.sql`) with analytical views (`sql/02_views.sql`); all 12 business questions live in `sql/03_analysis.sql`.
- The risk-component maths in `src/risk_scoring.py` is vectorised (≈3× faster than scoring pair by pair).

First load on a fresh clone (with the committed cache) takes about 5–15 s including the first SQL query; later interactions reuse in-memory state.

### Deploy (Streamlit Community Cloud / Docker / Hugging Face Spaces)
**Live demo:** https://food-waste-and-price-intelligence.streamlit.app (Streamlit Community Cloud, deployed from `main` → `app.py`).
The repo also ships a `Dockerfile` that runs the dashboard on port 7860 (the port Hugging Face Spaces expects):
1. Create a free account at https://huggingface.co and a new **Docker** Space.
2. Push this repository to the Space (or upload it), or run it anywhere Docker runs: `docker build -t mandi-app .` then `docker run -p 7860:7860 mandi-app`.

The committed cache keeps startup within the free-tier memory budget; after a data refresh, rebuild the cache with `python -m scripts.build_cache --sql` and commit the updated files. CI: `.github/workflows/tests.yml` runs `pytest -q` on every push.

### Tests
`pytest -q` runs 25 tests: cleaning, AGMARKNET header mapping, error handling, risk bounds/behaviour on a constructed glut, forecasting hold-out, anomalies/insights, a test on the real data.gov.in record format, a price-only (no arrivals) test, the arrivals-file loader + district-arrivals merge, the live-fetch parser, the SQLite star schema + every catalog query, the fruit/vegetable grouping, and render tests of the 4 top-level pages (Overview, Vegetables, Fruits, Cereals & Others — rendering a page runs all of its tabs).

## 7. Dashboard pages
Navigation sits in the top bar with **four sections** — **Overview**, **Vegetables**, **Fruits** and **Cereals & Others**:

- **Overview** has tabs: **Dashboard** (KPIs, price trends, surplus-risk ranking, a plain-language “What am I looking at?” guide) · **Data & Quality** (cleaning report, arrivals coverage by year, sources) · **SQL Explorer** (runs `sql/03_analysis.sql` against a SQLite star schema built from the cleaned data, plus your own SQL) · **About the Project**.
- **Each commodity section** (Vegetables / Fruits / Cereals & Others) has the same tabs, filtered to that group:
  **📊 Overview** (the section’s own landing tab: monthly price trend of its most-traded commodities, biggest 30-day movers, full price summary, latest surplus-risk snapshot and a guide to the other tabs) ·
  **🥕 Commodity Intelligence** · **⚠️ Surplus & Wastage Risk** · **📈 Price Forecasting** · **🌧️ Weather & Seasonality** · **🏪 Market Comparison** · **💡 Insights & Recommendations**.
  Each section header also shows the share of rows that carry daily arrivals (so it is obvious where the arrival signal is available).

Every tab follows the sidebar filters (commodity, market, date range, risk weights). The sidebar commodity and market lists are scoped to the section you are on (e.g. on **Vegetables** only vegetable commodities are listed; **Overview** lists all). Tables use plain-language column names (e.g. “Avg price in next 14 days vs normal (%)” instead of formula names) and each metric has a short explanation. CSV downloads for filtered data, risk table and forecasts, and a Markdown report on the Insights tab.

## 8. Screenshots
![Overview](reports/screenshots/overview.png)
![Vegetables section — Overview tab](reports/screenshots/vegetables.png)
![Surplus & Wastage Risk](reports/screenshots/surplus_risk.png)

## 9. Results
The app runs on the included real AGMARKNET/Open-Meteo data (877,163 cleaned price rows for 121 commodities, 358 markets, 2020–2026; daily district arrivals for 2020 – Oct 2025). Coverage by section:

| Section | Price rows | Commodities | Markets | Daily arrivals available |
|---|---|---|---|---|
| Vegetables | 516,978 | 45 | 197 | ~71% of rows |
| Fruits | 77,482 | 20 | 128 | ~62% of rows |
| Cereals & Others (cereals, pulses, spices, oil seeds, dry fruits) | 282,703 | 56 | 353 | ~58% of rows |

The synthetic sample remains only for tests and for a fresh clone without data: on it the pipeline behaves as designed (e.g. Gradient Boosting beat both baselines on several series; High-risk days were followed by continued above-normal arrivals), but **those are pipeline checks, not findings about Karnataka markets**.

## 10. Limitations & assumptions
- Risk score is a proxy; no verified food-waste data is used.
- Seasonal and arrival baselines use the full history of each series (descriptive), so the historical risk trend is in-sample.
- Market price gaps ignore transport, commission and quality grade.
- Rainfall is linked to the market's district; upstream growing-area weather is not captured.
- AGMARKNET reporting gaps and unit inconsistencies can affect results; check the Data & Quality page.
- Forecast intervals are approximate; short or irregular series are not forecast.

## 11. Future work
Production (DES) and cold-storage capacity data; growing-district weather; SQLite store with a scheduled API job; probabilistic models (e.g. quantile GBM); other states; farmer SMS alerts.
