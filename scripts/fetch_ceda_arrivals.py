"""Fetch district-level daily mandi arrivals (tonnes) for Karnataka from the CEDA AGMARKNET mirror.

The data.gov.in price feed has no arrival quantities. CEDA (Ashoka University) mirrors
AGMARKNET's mandi data, including daily arrivals by district:
    POST https://agmarknet.ceda.ashoka.edu.in/api/quantities
    {"state_id": 29, "commodity_id": <id>, "district_id": <id>, "calculation_type": "d",
     "start_date": "2020-01-01", "end_date": "2025-12-31"}
    -> {"data": [{"t": "2025-10-30", "qty": 212.76, ...}, ...]}

One call returns the whole daily series for one district x commodity. The mirror's
quantities currently end on 30 Oct 2025.

Output (data/raw/agmarknet_karnataka_arrivals_daily.csv.gz):
    date, district, commodity, arrivals_tonnes, source
where district is the app's canonical district name and arrivals_tonnes is the
district's total daily arrivals across its reporting markets (tonnes/day).

Resumable: each finished district x commodity pair is checkpointed under
data/processed/ceda_arrivals_partial/ and skipped on the next run.
"""
import argparse
import concurrent.futures as cf
import csv
import difflib
import re
import sys
import time

import pandas as pd
import requests

from src.config import DATA_PROCESSED, DATA_RAW, COMMODITY_ALIASES, DISTRICT_ALIASES

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

API = "https://agmarknet.ceda.ashoka.edu.in/api/quantities"
STATE_ID = 29  # Karnataka
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Content-Type": "application/json"}
PARTIAL = DATA_PROCESSED / "ceda_arrivals_partial"
SOURCE = "CEDA AGMARKNET mirror (agmarknet.ceda.ashoka.edu.in) daily arrivals, district total"

# app commodity name (lower) -> CEDA catalogue name (lower) for names the fuzzy match misses
CEDA_NAME_ALIASES = {
    "jack fruit(ripe)": "jack fruit",
    "elephant yam(suran)/amorphophallus": "elephant yam (suran)",
    # CEDA's separate "Ladies Finger" entry has no quantities; its "Bhindi (Ladies Finger)" series does
    "ladies finger": "bhindi (ladies finger)",
    # cereals / pulses / oil seeds whose names differ from the data.gov.in spelling
    "paddy(common)": "paddy(dhan)(common)",
    "red gram split/arhar dal/tur dal": "arhar dal (tur dal)",
    "red gram/arhar/tur(whole)": "arhar (tur/red gram)(whole)",
    "sunflower/sunflower seed": "sunflower",
}
# app canonical district -> CEDA (Census 2011) district id
CEDA_DISTRICT_IDS = {
    "Belagavi": 555, "Bagalkot": 556, "Vijayapura": 557, "Bidar": 558, "Raichur": 559, "Koppal": 560,
    "Gadag": 561, "Dharwad": 562, "Uttara Kannada": 563, "Haveri": 564, "Ballari": 565, "Chitradurga": 566,
    "Davanagere": 567, "Shivamogga": 568, "Udupi": 569, "Chikkamagaluru": 570, "Tumakuru": 571,
    "Bengaluru Urban": 572, "Mandya": 573, "Hassan": 574, "Dakshina Kannada": 575, "Kodagu": 576,
    "Mysuru": 577, "Chamarajanagar": 578, "Kalaburagi": 579, "Yadgir": 580, "Kolar": 581,
    "Chikkaballapur": 582, "Bengaluru Rural": 583, "Ramanagara": 584,
}


def standardise(df: pd.DataFrame) -> pd.DataFrame:
    from src.preprocessing import _std_name
    df = df.copy()
    df["district"] = _std_name(df["district"].astype(object).fillna("Unknown"), DISTRICT_ALIASES)
    df["commodity"] = _std_name(df["commodity"], COMMODITY_ALIASES)
    return df


def ceda_commodity_ids() -> dict:
    data = requests.get("https://agmarknet.ceda.ashoka.edu.in/api/commodities", headers=HEADERS, timeout=60).json()["data"]
    return {c["commodity_disp_name"].strip().lower(): int(c["commodity_id"]) for c in data}


def match_commodity(name: str, cmap: dict):
    key = name.strip().lower()
    key = CEDA_NAME_ALIASES.get(key, key)
    if key in cmap:
        return cmap[key]
    close = difflib.get_close_matches(key, list(cmap), n=1, cutoff=0.85)
    return cmap[close[0]] if close else None


def load_done(path) -> set:
    if path.exists() and path.stat().st_size:
        with open(path, newline="", encoding="utf-8") as fh:
            return {(r["district"], r["commodity"]) for r in csv.DictReader(fh)}
    return set()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", default=str(DATA_RAW / "agmarknet_datagov_karnataka_prices.csv.gz"))
    ap.add_argument("--out", default=str(DATA_RAW / "agmarknet_karnataka_arrivals_daily.csv.gz"))
    ap.add_argument("--start", default="2020-01-01")
    ap.add_argument("--end", default="2025-12-31")
    ap.add_argument("--min-rows", type=int, default=5, help="skip district x commodity pairs with fewer price rows")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()

    PARTIAL.mkdir(parents=True, exist_ok=True)
    done_path, values_path = PARTIAL / "done.csv", PARTIAL / "values.csv"
    done = load_done(done_path)

    prices = pd.read_csv(a.prices, usecols=["district", "commodity"])
    prices = standardise(prices)
    pairs = prices.groupby(["district", "commodity"]).size().reset_index(name="n")
    pairs = pairs[pairs["n"] >= a.min_rows].reset_index(drop=True)

    cmap = ceda_commodity_ids()
    pairs["cmd_id"] = pairs["commodity"].map(lambda c: match_commodity(c, cmap))
    pairs["dist_id"] = pairs["district"].map(CEDA_DISTRICT_IDS)
    skipped_d = sorted(pairs.loc[pairs["dist_id"].isna(), "district"].unique().tolist())
    if skipped_d:
        print("districts without CEDA data (skipped):", skipped_d, flush=True)
    no_cmd = sorted(pairs.loc[pairs["cmd_id"].isna() & pairs["dist_id"].notna(), "commodity"].unique().tolist())
    if no_cmd:
        print("commodities without a CEDA match (skipped):", no_cmd, flush=True)
    pairs = pairs.dropna(subset=["cmd_id", "dist_id"]).reset_index(drop=True)
    pairs["cmd_id"] = pairs["cmd_id"].astype(int)
    pairs["dist_id"] = pairs["dist_id"].astype(int)
    todo = [r for r in pairs.itertuples() if (r.district, r.commodity) not in done]
    print(f"pairs: {len(pairs)} | done: {len(pairs) - len(todo)} | to do: {len(todo)}", flush=True)

    if not done_path.exists():
        with open(done_path, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerow(["district", "commodity"])

    def fetch(row):
        body = {"state_id": STATE_ID, "commodity_id": int(row.cmd_id), "district_id": int(row.dist_id),
                "calculation_type": "d", "start_date": a.start, "end_date": a.end}
        for attempt in range(4):
            try:
                r = requests.post(API, json=body, headers=HEADERS, timeout=600)
                if r.status_code != 200:
                    time.sleep(5 * (attempt + 1))
                    continue
                j = r.json()
                data = j.get("data")
                if data is None:
                    time.sleep(5 * (attempt + 1))
                    continue
                rows = []
                for x in data:
                    q = x.get("qty")
                    if x.get("t") and q is not None:
                        rows.append((x["t"], float(q)))
                return row.district, row.commodity, rows, 200
            except Exception:
                time.sleep(5 * (attempt + 1))
        return row.district, row.commodity, None, -1

    t0 = time.time()
    ok = failed = 0
    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        futures = [ex.submit(fetch, r) for r in todo]
        for i, fut in enumerate(cf.as_completed(futures), start=1):
            district, commodity, rows, status = fut.result()
            if status == 200:
                ok += 1
                with open(done_path, "a", newline="", encoding="utf-8") as fh:
                    csv.writer(fh).writerow([district, commodity])
                if rows:
                    with open(values_path, "a", newline="", encoding="utf-8") as fh:
                        w = csv.writer(fh)
                        for date, qty in rows:
                            w.writerow([date, district, commodity, qty])
            else:
                failed += 1
            if i % 20 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)} | ok={ok} failed={failed} | {i / max(time.time() - t0, 1):.1f} pairs/s", flush=True)

    if values_path.exists() and values_path.stat().st_size:
        vals = pd.read_csv(values_path, header=None, names=["date", "district", "commodity", "arrivals_tonnes"],
                           dtype={"district": str, "commodity": str})
        vals = vals.drop_duplicates(["date", "district", "commodity"], keep="last")
        vals["date"] = pd.to_datetime(vals["date"]).dt.strftime("%Y-%m-%d")
        vals["arrivals_tonnes"] = pd.to_numeric(vals["arrivals_tonnes"], errors="coerce")
        vals = vals.dropna(subset=["arrivals_tonnes"]).sort_values(["district", "commodity", "date"])
        vals["source"] = SOURCE
        vals.to_csv(a.out, index=False, compression="infer")
        print(f"wrote {len(vals):,} rows ({vals['district'].nunique()} districts, {vals['commodity'].nunique()} commodities, "
              f"{vals['date'].min()} -> {vals['date'].max()}) -> {a.out}", flush=True)
    print(f"done: {ok} ok, {failed} failed in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
