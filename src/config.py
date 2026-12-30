"""Central configuration: paths, units, thresholds and default risk weights."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
DATA_SAMPLE = ROOT / "data" / "sample"
REPORTS = ROOT / "reports"


def _load_dotenv(path: Path) -> None:
    """Load KEY=VALUE pairs from .env into os.environ (variables already set win)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(ROOT / ".env")

PRICE_UNIT = "₹/quintal"
ARRIVAL_UNIT = "tonnes"

# Canonical column schema used throughout the app
PRICE_COLS = ["date", "state", "district", "market", "commodity", "variety",
              "min_price", "max_price", "modal_price", "arrivals_tonnes", "source"]
RAIN_COLS = ["date", "district", "rainfall_mm", "source"]

# Default risk-score weights (configurable in the UI). Must sum to 1.
DEFAULT_WEIGHTS = {"arrival_anomaly": 0.35, "price_decline": 0.30,
                   "volatility": 0.15, "seasonal": 0.10, "weather": 0.10}
RISK_BANDS = {"Low": (0.0, 0.33), "Moderate": (0.33, 0.60), "High": (0.60, 1.01)}
RISK_COLOURS = {"Low": "#2e7d32", "Moderate": "#f9a825", "High": "#c62828"}

# Name standardisation (extend as new raw spellings are seen)
COMMODITY_ALIASES = {
    "tomato": "Tomato", "tomatoes": "Tomato", "tamota": "Tomato",
    "onion": "Onion", "onions": "Onion", "big onion": "Onion",
    "potato": "Potato", "potatoes": "Potato", "aloo": "Potato",
    "cabbage": "Cabbage", "carrot": "Carrot", "beans": "Beans",
    "green chilli": "Green Chilli", "green chilly": "Green Chilli", "chilli green": "Green Chilli",
}
MARKET_ALIASES = {
    "bangalore": "Bengaluru", "binny mill (f&v), bangalore": "Bengaluru",
    "mysore": "Mysuru", "mysore (bandipalya)": "Mysuru", "hubli": "Hubballi",
    "hubli (amaragol)": "Hubballi", "belgaum": "Belagavi",
}
MIN_FORECAST_OBS = 120

# Karnataka districts: canonical name -> (lat, lon of district HQ, old/AGMARKNET spellings)
DISTRICTS = {
    "Bengaluru Urban": (12.97, 77.59, ["bangalore", "bangalore urban", "bengaluru"]),
    "Bengaluru Rural": (13.29, 77.54, ["bangalore rural"]),
    "Mysuru": (12.30, 76.64, ["mysore"]), "Kolar": (13.14, 78.13, []),
    "Chikkaballapur": (13.43, 77.73, ["chickballapura", "chikkaballapura", "chikballapur"]),
    "Tumakuru": (13.34, 77.10, ["tumkur"]), "Mandya": (12.52, 76.90, []),
    "Hassan": (13.01, 76.10, []), "Chikkamagaluru": (13.32, 75.77, ["chikmagalur", "chickmagalur"]),
    "Shivamogga": (13.93, 75.57, ["shimoga"]), "Davanagere": (14.46, 75.92, ["davangere"]),
    "Chitradurga": (14.23, 76.40, []), "Ballari": (15.14, 76.92, ["bellary"]),
    "Vijayanagara": (15.27, 76.39, ["hospet"]), "Raichur": (16.20, 77.36, []),
    "Koppal": (15.35, 76.15, []), "Kalaburagi": (17.33, 76.83, ["gulbarga"]),
    "Bidar": (17.91, 77.52, []), "Vijayapura": (16.83, 75.71, ["bijapur"]),
    "Bagalkot": (16.18, 75.70, ["bagalkote"]), "Belagavi": (15.85, 74.50, ["belgaum"]),
    "Dharwad": (15.46, 75.01, ["hubli", "hubballi"]), "Gadag": (15.43, 75.63, []),
    "Haveri": (14.79, 75.40, []), "Uttara Kannada": (14.80, 74.13, ["karwar", "uttar kannad"]),
    "Udupi": (13.34, 74.75, []), "Dakshina Kannada": (12.87, 74.84, ["mangalore", "dakshin kannad"]),
    "Kodagu": (12.42, 75.74, ["coorg", "madikeri"]), "Chamarajanagar": (11.93, 76.94, ["chamrajnagar"]),
    "Ramanagara": (12.72, 77.28, ["ramanagaram"]), "Yadgir": (16.77, 77.14, []),
}
DISTRICT_ALIASES = {a: k for k, (_, _, al) in DISTRICTS.items() for a in al + [k.lower()]}
# AGMARKNET 2.0 / data.gov.in spellings that do not follow the "alias" pattern above
DISTRICT_ALIASES.update({
    "mangalore(dakshin kannad)": "Dakshina Kannada",
    "karwar(uttar kannad)": "Uttara Kannada",
    "madikeri(kodagu)": "Kodagu",
    "kalburgi": "Kalaburagi",
    "yadgiri": "Yadgir",
})
