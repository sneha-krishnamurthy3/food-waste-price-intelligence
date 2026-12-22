# Data sources in `data/raw`

| File | Real or generated? | Source | Coverage | Downloaded / generated |
|---|---|---|---|---|
| `rainfall_karnataka_openmeteo.csv` | **Real** | Open-Meteo historical archive (ERA5 reanalysis, CC BY 4.0) via `python -m scripts.fetch_rainfall` | Daily rainfall, 31 Karnataka district HQs, 2022-01-01 to 2026-11-15 | 22 Nov 2026 |

## Important

- The generated AGMARKNET file (`agmarknet_karnataka_2015_2026_full.csv`) has been moved to
  `data/sample/SYNTHETIC_agmarknet_karnataka_2015_2026_full.csv`. It is **synthetic** - produced by
  `scripts/generate_full_agmarknet_2015_2026.py` and calibrated to real AGMARKNET price ranges and known market
  events - not government data. It is **excluded from git** (see `.gitignore`).
- The app treats every non-rain CSV in `data/raw` as real ("Real files in data/raw"), so never place generated
  files here and present them as AGMARKNET data in demos or reports.
- For real price/arrival data, export from https://agmarknet.gov.in or use the data.gov.in API (see README,
  "Getting the real data"), and record the download date and coverage here.
- `data/sample/SYNTHETIC_*.csv` is also synthetic and clearly labelled in the app.
