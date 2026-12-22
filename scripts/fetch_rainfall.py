"""Download REAL daily rainfall for every Karnataka district HQ.

Primary source in the project design is IMD (https://www.imdpune.gov.in gridded rainfall).
When IMD files are not available, this script uses the Open-Meteo Historical Weather API
(https://open-meteo.com, ERA5 reanalysis, CC BY 4.0, free for non-commercial use).
Rows are labelled with their real source; nothing is synthetic.

    python -m scripts.fetch_rainfall --from 2022-01-01
"""
import argparse
import time
import pandas as pd
import requests
from src.config import DISTRICTS

URL = "https://archive-api.open-meteo.com/v1/archive"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", default="2022-01-01")
    ap.add_argument("--to", dest="end", default=(pd.Timestamp.today() - pd.Timedelta(days=7)).strftime("%Y-%m-%d"))
    ap.add_argument("--out", default="data/raw/rainfall_karnataka_openmeteo.csv")
    a = ap.parse_args()
    frames = []
    for name, (lat, lon, _) in DISTRICTS.items():
        params = {"latitude": lat, "longitude": lon, "start_date": a.start, "end_date": a.end,
                  "daily": "precipitation_sum", "timezone": "Asia/Kolkata"}
        for attempt in range(6):
            try:
                r = requests.get(URL, params=params, timeout=90)
                if r.status_code == 429:
                    raise requests.HTTPError("rate limited")
                r.raise_for_status()
                break
            except requests.RequestException as e:
                wait = 10 * (attempt + 1)
                print(f"  {name}: {e.__class__.__name__}, retrying in {wait}s")
                time.sleep(wait)
        else:
            raise SystemExit(f"Failed for {name}; rerun later.")
        d = r.json()["daily"]
        frames.append(pd.DataFrame({"date": d["time"], "district": name, "rainfall_mm": d["precipitation_sum"]}))
        print(f"{name}: {len(d['time'])} days")
        time.sleep(1.5)
    df = pd.concat(frames, ignore_index=True)
    df["source"] = f"Open-Meteo ERA5 archive (downloaded {pd.Timestamp.today():%Y-%m-%d})"
    df.to_csv(a.out, index=False)
    print(f"Saved {len(df):,} rows → {a.out}")


if __name__ == "__main__":
    main()
