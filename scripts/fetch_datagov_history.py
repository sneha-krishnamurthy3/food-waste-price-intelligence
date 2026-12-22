"""Download real historical AGMARKNET mandi prices for Karnataka from data.gov.in.

Dataset: "Variety-wise Daily Market Prices Data of Commodity" (AGMARKNET via data.gov.in, GODL licence)
https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity
Resource id: 35985678-0d79-46b4-9ed6-6f13308a1d24

Usage (get a free API key by registering at https://www.data.gov.in → My Account → API key):
    python -m scripts.fetch_datagov_history --key YOUR_KEY
    python -m scripts.fetch_datagov_history --key YOUR_KEY --commodities Tomato Onion Potato --from 2023-01-01

Note: this resource has prices but NO arrival quantities. For arrivals, export the
"Price and Arrivals" report from https://agmarknet.gov.in and put the file in data/raw/ too;
the app merges files on date × market × commodity.
"""
import argparse
import os
import time
import pandas as pd
import requests

URL = "https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"
DEFAULT_COMMODITIES = ["Tomato", "Onion", "Potato", "Cabbage", "Carrot", "Beans", "Green Chilli"]


def fetch(key, state, commodity, page=1000, pause=0.5, max_pages=None):
    rows, offset, n = [], 0, 0
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    while max_pages is None or n < max_pages:
        n += 1
        params = {"api-key": key, "format": "json", "limit": page, "offset": offset,
                  "filters[State]": state, "filters[Commodity]": commodity}
        for attempt in range(6):
            try:
                r = requests.get(URL, params=params, headers=headers, timeout=20)
                if r.status_code == 429 or "Rate limit" in r.text[:100]:
                    raise requests.HTTPError("rate limited")
                r.raise_for_status()
                break
            except requests.RequestException as e:
                print(f"\n  {commodity} offset {offset}: {e.__class__.__name__}, retrying")
                time.sleep(10 * (attempt + 1))
        else:
            raise SystemExit("data.gov.in not responding; rerun later (already-fetched commodities are lost).")
        recs = r.json().get("records", [])
        rows += recs
        print(f"  {commodity}: {len(rows)} rows", end="\r")
        if len(recs) < page:
            break
        offset += page
        time.sleep(pause)
    print()
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", default=os.getenv("DATA_GOV_IN_API_KEY"))
    ap.add_argument("--state", default="Karnataka")
    ap.add_argument("--commodities", nargs="+", default=DEFAULT_COMMODITIES)
    ap.add_argument("--from", dest="start", default="2020-01-01", help="keep rows on/after YYYY-MM-DD")
    ap.add_argument("--page", type=int, default=1000)
    ap.add_argument("--max-pages", type=int, default=None, help="for quick tests")
    ap.add_argument("--out", default="data/raw/agmarknet_datagov_karnataka_prices.csv")
    a = ap.parse_args()
    if not a.key:
        raise SystemExit("Pass --key or set DATA_GOV_IN_API_KEY (free from data.gov.in).")
    frames = [fetch(a.key, a.state, c, a.page, max_pages=a.max_pages) for c in a.commodities]
    df = pd.concat([f for f in frames if not f.empty], ignore_index=True)
    if df.empty:
        raise SystemExit("No records returned. Check the key, state and commodity names.")
    df.columns = [c.lower() for c in df.columns]
    df["arrival_date"] = pd.to_datetime(df["arrival_date"], dayfirst=True, errors="coerce")
    if a.start:
        df = df[df["arrival_date"] >= a.start]
    df["source"] = f"data.gov.in AGMARKNET (downloaded {pd.Timestamp.today():%Y-%m-%d})"
    df.to_csv(a.out, index=False)
    print(f"Saved {len(df):,} rows, {df['arrival_date'].min():%Y-%m-%d} → {df['arrival_date'].max():%Y-%m-%d}, "
          f"{df['market'].nunique()} markets → {a.out}")


if __name__ == "__main__":
    main()
