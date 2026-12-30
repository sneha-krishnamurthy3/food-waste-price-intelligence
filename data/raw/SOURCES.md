# Data sources in `data/raw`

| File | Real or generated? | Source | Coverage | Downloaded |
|---|---|---|---|---|
| `agmarknet_datagov_karnataka_prices.csv.gz` | **Real** | data.gov.in AGMARKNET, resource `35985678-0d79-46b4-9ed6-6f13308a1d24` (Government Open Data Licence - India) | 1,007,774 records downloaded, 877,163 cleaned rows (2020 filter + cleaning); 2020-01-01 to 2026-12-27; 358 markets; 121 commodities: AGMARKNET **Fruits & Vegetables** groups plus **Cereals, Pulses, Spices, Oil Seeds, Dry Fruits**; **prices only, no arrivals**. Committed gzipped (8.1 MB); the uncompressed CSV is gitignored | 23–28 Dec 2026 |
| `agmarknet_karnataka_arrivals_daily.csv.gz` | **Real** | CEDA AGMARKNET mirror, https://agmarknet.ceda.ashoka.edu.in (`/api/quantities`, daily district arrivals) via `python -m scripts.fetch_ceda_arrivals` | Daily district-level wholesale arrivals (tonnes/day) for Karnataka: 554,325 rows, 29 districts, 113 commodities, 2020-01-01 to **2025-10-30**. District totals; the app splits each district total evenly across the district's markets. Covers all fruit & vegetable commodities plus most cereals, pulses, spices, oil seeds and dry fruits (~66% of all cleaned price rows overall). Committed gzipped (2.1 MB) | 26–30 Dec 2026 |
| `rainfall_karnataka_openmeteo.csv` | **Real** | Open-Meteo historical archive (ERA5 reanalysis, CC BY 4.0) via `python -m scripts.fetch_rainfall` | Daily rainfall, 31 Karnataka district HQs, 2022-01-01 to 2026-11-15 | 22 Nov 2026 |

## Notes

- The data.gov.in price feed has **no arrival quantities**. Arrivals come from the CEDA AGMARKNET mirror instead
  (daily district totals, through 30 Oct 2025). They are merged into `arrivals_tonnes` when `data/raw` is loaded:
  each district total is split evenly across the district's markets. Bengaluru South and Vijayanagara are not in the
  CEDA mirror (no arrivals); from Nov 2025 onward the app has prices only, so the arrival-anomaly component is
  computed wherever arrivals exist and skipped (weights renormalised) elsewhere.
- Daily snapshots (`datagov_snapshot_YYYYMMDD.csv`) can be added by the app's **Live data** panel or by the daily
  GitHub Action (`.github/workflows/refresh-data.yml`, needs the `DATA_GOV_IN_API_KEY` repository secret).
- The large generated AGMARKNET demo file is no longer in the project. The small `data/sample/SYNTHETIC_*.csv`
  files remain for tests and for a fresh clone with no real data; they are clearly labelled in the app.
- Never place generated or synthetic files in `data/raw` and present them as AGMARKNET data.
