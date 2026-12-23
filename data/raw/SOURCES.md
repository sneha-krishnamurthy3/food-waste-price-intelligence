# Data sources in `data/raw`

| File | Real or generated? | Source | Coverage | Downloaded |
|---|---|---|---|---|
| `agmarknet_datagov_karnataka_prices.csv.gz` | **Real** | data.gov.in AGMARKNET, resource `35985678-0d79-46b4-9ed6-6f13308a1d24` (Government Open Data Licence - India) | 1,660,941 records downloaded, 693,727 kept after the 2020 filter; 2020-01-01 to 2026-12-22; 210 markets; all AGMARKNET **Fruits & Vegetables** groups (65 commodities traded in Karnataka); **prices only, no arrivals**. Committed gzipped (5.1 MB); the uncompressed CSV is gitignored | 23 Dec 2026 |
| `rainfall_karnataka_openmeteo.csv` | **Real** | Open-Meteo historical archive (ERA5 reanalysis, CC BY 4.0) via `python -m scripts.fetch_rainfall` | Daily rainfall, 31 Karnataka district HQs, 2022-01-01 to 2026-11-15 | 22 Nov 2026 |

## Notes

- The data.gov.in price feed has **no arrival quantities**, so the risk score's arrival-anomaly component is skipped
  (weights renormalised) and the app says so. An AGMARKNET "Price and Arrivals" export placed here would enable it.
- Daily snapshots (`datagov_snapshot_YYYYMMDD.csv`) can be added by the app's **Live data** panel or by the daily
  GitHub Action (`.github/workflows/refresh-data.yml`, needs the `DATA_GOV_IN_API_KEY` repository secret).
- The large generated AGMARKNET demo file is no longer in the project. The small `data/sample/SYNTHETIC_*.csv`
  files remain for tests and for a fresh clone with no real data; they are clearly labelled in the app.
- Never place generated or synthetic files in `data/raw` and present them as AGMARKNET data.
