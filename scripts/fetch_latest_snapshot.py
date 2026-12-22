"""Fetch the latest AGMARKNET snapshot from data.gov.in (used by the daily GitHub Action).

Usage:
    python -m scripts.fetch_latest_snapshot

Needs DATA_GOV_IN_API_KEY in the environment (free from data.gov.in → My Account).
Exits quietly when the key is missing so scheduled runs stay green until it is configured.
"""
import os

from src import data_collection as dc


def main() -> None:
    if not os.getenv("DATA_GOV_IN_API_KEY"):
        print("DATA_GOV_IN_API_KEY not set - skipping the live fetch.")
        return
    df = dc.fetch_datagov_prices()
    if df.empty:
        print("No records returned - nothing saved.")
        return
    print(f"Saved {len(df):,} rows to {dc.save_snapshot(df)}")


if __name__ == "__main__":
    main()
