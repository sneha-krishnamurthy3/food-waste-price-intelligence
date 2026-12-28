"""Pre-build the app's disk cache (cleaned data + risk components) so the first page load is fast.

Usage:  python -m scripts.build_cache

The cache lives in data/processed/app_cache and is rebuilt automatically by the app whenever the raw
data files change (fingerprint), so running this is optional - it only saves the first-load time.
"""
import time

from src import state


def main() -> None:
    t0 = time.time()
    key = state.data_key()
    prices, rain, comp, report, source = state.build(key)
    print(f"cache {key}: {len(prices):,} price rows, {len(comp):,} risk rows in {time.time() - t0:.1f}s -> {state.CACHE_DIR}")


if __name__ == "__main__":
    main()
