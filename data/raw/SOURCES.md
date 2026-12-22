# Data sources in `data/raw`

| File | Real or generated? | Source | Coverage | Downloaded / generated |
|---|---|---|---|---|
| `rainfall_karnataka_openmeteo.csv` | **Real** | Open-Meteo historical archive (ERA5 reanalysis, CC BY 4.0) via `python -m scripts.fetch_rainfall` | Daily rainfall, 31 Karnataka district HQs, 2022-01-01 to 2026-11-15 | 22 Nov 2026 |
| `agmarknet_karnataka_2015_2026_full.csv` | **Generated (synthetic)** | `scripts/generate_full_agmarknet_2015_2026.py` - calibrated to real AGMARKNET price ranges and known market events (2019 onion spike, 2023 tomato spike, COVID shock), but **not** government data | Daily 2015-01-01 to 2026-11-22, 6 markets, 7 commodities | Generated 22 Nov 2026 |

## Important

- `agmarknet_karnataka_2015_2026_full.csv` is **excluded from git** (see `.gitignore`) because it is synthetic. The app treats every non-rain CSV in `data/raw` as real ("Real files in data/raw"), so do not present this file as AGMARKNET data in demos or reports.
- For real price/arrival data, export from https://agmarknet.gov.in or use the data.gov.in API (see README, "Getting the real data"), and record the download date and coverage here.
- `data/sample/SYNTHETIC_*.csv` is also synthetic and clearly labelled in the app.
