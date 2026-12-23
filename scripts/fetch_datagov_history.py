"""Download real historical AGMARKNET mandi prices for Karnataka from data.gov.in.

Dataset: "Variety-wise Daily Market Prices Data of Commodity" (AGMARKNET via data.gov.in, GODL licence)
https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity
Resource id: 35985678-0d79-46b4-9ed6-6f13308a1d24

Resumable: each commodity is saved to data/processed/partial/ as soon as it is
fetched, and the merged output is rebuilt after every commodity. An interrupted
run continues where it stopped (rerun the same command).

Usage (get a free API key at https://www.data.gov.in -> My Account -> API key,
or put it in .env as DATA_GOV_IN_API_KEY):
    python -m scripts.fetch_datagov_history
    python -m scripts.fetch_datagov_history --commodities Tomato Onion Potato --from 2020-01-01

Note: this resource has prices but NO arrival quantities. For arrivals, export the
"Price and Arrivals" report from https://agmarknet.gov.in and put the file in data/raw/ too;
the app merges files on date x market x commodity.
"""
import argparse
import os
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

from src.config import DATA_PROCESSED  # importing config also loads .env

# Windows consoles default to cp1252 and crash on some commodity names.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

URL = "https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"
DEFAULT_COMMODITIES = ["Tomato", "Onion", "Potato", "Cabbage", "Carrot", "Beans", "Green Chilli"]
PARTIAL_DIR = DATA_PROCESSED / "partial"


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def fetch(key, state, commodity, page=1000, pause=0.5, max_pages=None):
    rows, offset, n, total = [], 0, 0, None
    while max_pages is None or n < max_pages:
        n += 1
        params = {"api-key": key, "format": "json", "limit": page, "offset": offset,
                  "filters[State]": state, "filters[Commodity]": commodity}
        r = None
        for attempt in range(4):
            try:
                r = requests.get(URL, params=params,
                                 headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}, timeout=30)
                if r.status_code == 429 or "Rate limit" in r.text[:100]:
                    raise requests.HTTPError("rate limited")
                r.raise_for_status()
                break
            except requests.RequestException as e:
                print(f"  {commodity} offset {offset}: {e.__class__.__name__}, retry {attempt + 1}/4", flush=True)
                time.sleep(5 * (attempt + 1))
        else:
            print(f"  {commodity}: giving up on this page, keeping what was fetched", flush=True)
            break
        recs = r.json().get("records", [])
        rows += recs
        total = r.json().get("total")
        print(f"  {commodity}: {len(rows):,} rows (page {n})", flush=True)
        if len(recs) < page:
            break
        offset += page
        time.sleep(pause)
    return pd.DataFrame(rows), total


def merge_partials(out: Path, start: str) -> pd.DataFrame | None:
    parts = sorted(PARTIAL_DIR.glob("*.csv"))
    if not parts:
        return None
    df = pd.concat([pd.read_csv(p) for p in parts], ignore_index=True)
    df.columns = [c.lower() for c in df.columns]
    df["arrival_date"] = pd.to_datetime(df["arrival_date"], dayfirst=True, errors="coerce")
    df = df.dropna(subset=["arrival_date"])
    if start:
        df = df[df["arrival_date"] >= start]
    df["source"] = f"data.gov.in AGMARKNET (downloaded {pd.Timestamp.today():%Y-%m-%d})"
    df.to_csv(out, index=False)
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", default=os.getenv("DATA_GOV_IN_API_KEY"))
    ap.add_argument("--state", default="Karnataka")
    ap.add_argument("--commodities", nargs="+", default=DEFAULT_COMMODITIES)
    ap.add_argument("--from", dest="start", default="2020-01-01", help="keep rows on/after YYYY-MM-DD")
    ap.add_argument("--page", type=int, default=1000)
    ap.add_argument("--pause", type=float, default=0.5)
    ap.add_argument("--max-pages", type=int, default=None, help="for quick tests")
    ap.add_argument("--force", action="store_true", help="refetch commodities that already have a partial file")
    ap.add_argument("--out", default="data/raw/agmarknet_datagov_karnataka_prices.csv.gz",
                    help="output file; a .gz suffix is written gzipped (recommended - the full produce history is large)")
    a = ap.parse_args()
    if not a.key:
        raise SystemExit("Pass --key or set DATA_GOV_IN_API_KEY (free from data.gov.in).")

    PARTIAL_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(a.out)
    merge_partials(out, a.start)  # bring the merged output up to date with existing partials
    done = 0
    for c in a.commodities:
        part = PARTIAL_DIR / f"{_slug(c)}.csv"
        if part.exists() and not a.force:
            print(f"{c}: already fetched ({part.name}), skipping", flush=True)
            continue
        df, total = fetch(a.key, a.state, c, a.page, a.pause, a.max_pages)
        if df.empty:
            continue
        if a.max_pages is not None:
            print("  test mode (--max-pages): partial not saved", flush=True)
        elif total is not None and len(df) < total:
            print(f"  {c}: incomplete ({len(df):,}/{total:,}) - not saved, rerun to continue", flush=True)
        else:
            df.to_csv(part, index=False)
            done += 1
            if done % 10 == 0:  # rebuilding the merged file is O(n); do it periodically, not every time
                merged = merge_partials(out, a.start)
                if merged is not None:
                    print(f"  merged so far: {len(merged):,} rows -> {out}", flush=True)

    df = merge_partials(out, a.start)
    if df is None or df.empty:
        raise SystemExit("No records returned. Check the key, state and commodity names.")
    print(f"Saved {len(df):,} rows, {df['arrival_date'].min():%Y-%m-%d} -> {df['arrival_date'].max():%Y-%m-%d}, "
          f"{df['market'].nunique()} markets -> {out}", flush=True)


if __name__ == "__main__":
    main()
