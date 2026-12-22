"""Download real daily rainfall for 2015-2021 and combine with 2022-2026."""
import time
import pandas as pd
import requests
from src.config import DISTRICTS, DATA_RAW

URL = "https://archive-api.open-meteo.com/v1/archive"
out_path = DATA_RAW / "rainfall_karnataka_openmeteo.csv"

# Load existing 2022-2026 if present
existing_df = pd.DataFrame()
if out_path.exists():
    try:
        existing_df = pd.read_csv(out_path)
        print(f"Loaded existing rainfall: {len(existing_df)} rows")
    except Exception as e:
        print("Could not load existing:", e)

frames = []
for name, (lat, lon, _) in DISTRICTS.items():
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": "2015-01-01",
        "end_date": "2021-12-31",
        "daily": "precipitation_sum",
        "timezone": "Asia/Kolkata"
    }
    for attempt in range(4):
        try:
            r = requests.get(URL, params=params, timeout=30)
            if r.status_code == 200:
                d = r.json().get("daily", {})
                times = d.get("time", [])
                rains = d.get("precipitation_sum", [])
                if times:
                    frames.append(pd.DataFrame({
                        "date": times,
                        "district": name,
                        "rainfall_mm": rains,
                        "source": "Open-Meteo ERA5 archive"
                    }))
                print(f"  {name}: {len(times)} days")
                break
            time.sleep(1)
        except Exception as e:
            time.sleep(2)
    time.sleep(0.3)

if frames:
    new_df = pd.concat(frames, ignore_index=True)
    combined = pd.concat([new_df, existing_df], ignore_index=True)
    combined = combined.drop_duplicates(subset=["date", "district"]).sort_values(["district", "date"])
    combined.to_csv(out_path, index=False)
    print(f"Total rainfall rows saved: {len(combined):,} ({combined['date'].min()} to {combined['date'].max()})")
