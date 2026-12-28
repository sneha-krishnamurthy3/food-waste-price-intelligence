import numpy as np
import pandas as pd
import pytest
from src import data_collection as dc
from src.preprocessing import clean_prices, clean_rain, daily_series
from src.risk_scoring import all_components, latest_risk, commodity_ranking, validate, categorise
from src.forecasting import evaluate
from src.insights import generate
from src.statistical_analysis import detect_anomalies


@pytest.fixture(scope="module")
def data():
    p, r = dc.generate_sample_data(start="2023-01-01", end="2024-12-31")
    p = p[p["commodity"].isin(["Tomato", "Onion"])]
    prices, rep = clean_prices(p)
    return prices, clean_rain(r), rep


def test_synthetic_is_labelled(data):
    assert (data[0]["source"] == dc.SYNTHETIC).all()


def test_cleaning(data):
    prices, _, rep = data
    assert rep["duplicates_removed"] > 0 and rep["invalid_prices_removed"] > 0
    assert (prices["modal_price"] > 0).all()
    assert set(prices["commodity"]) == {"Tomato", "Onion"}  # 'tomato ' standardised
    assert not prices.duplicated(["date", "market", "commodity", "variety"]).any()


def test_agmarknet_csv_mapping(tmp_path):
    f = tmp_path / "a.csv"
    pd.DataFrame({"Price Date": ["01 Jan 2024"], "Market Name": ["Binny Mill (F&V), Bangalore"],
                  "Commodity": ["Tomato"], "Modal Price (Rs./Quintal)": [1500]}).to_csv(f, index=False)
    out, _ = clean_prices(dc.read_price_csv(f))
    assert out.iloc[0]["market"] == "Bengaluru" and out.iloc[0]["modal_price"] == 1500


def test_missing_columns_error(tmp_path):
    f = tmp_path / "b.csv"
    pd.DataFrame({"x": [1]}).to_csv(f, index=False)
    with pytest.raises(ValueError):
        dc.read_price_csv(f)


def test_risk_scores(data):
    comp = all_components(data[0], data[1])
    assert comp["risk_score"].dropna().between(0, 1).all()
    lat = latest_risk(comp)
    assert set(lat["risk_category"]) <= {"Low", "Moderate", "High"}
    assert len(commodity_ranking(lat)) == 2
    assert len(validate(comp)) == 3
    assert categorise(0.1) == "Low" and categorise(0.5) == "Moderate" and categorise(0.9) == "High"


def test_add_score_matches_score():
    from src.risk_scoring import add_score, score
    df = pd.DataFrame({"arrival_anomaly": [0.5, None, 0.2], "price_decline": [0.1, 0.2, None],
                       "volatility": [0.3, 0.4, 0.5], "seasonal": [None, 0.1, 0.1],
                       "weather": [np.nan, np.nan, np.nan]})
    a = score(df).to_numpy()
    b = add_score(df)["risk_score"].to_numpy()
    assert np.allclose(a, b, equal_nan=True)


def test_glut_raises_arrival_component():
    idx = pd.date_range("2022-01-01", periods=800)
    ts = pd.DataFrame({"modal_price": 1000.0, "arrivals_tonnes": 100.0}, index=idx)
    ts.iloc[-14:, 1] = 250  # glut
    ts.iloc[-14:, 0] = 700  # falling price
    from src.risk_scoring import components, score
    c = components(ts)
    assert c["arrival_anomaly"].iloc[-1] > 0.5 and c["price_decline"].iloc[-1] == 1
    assert score(c).iloc[-1] > score(c).iloc[-30]


def test_forecast_no_leakage_and_metrics(data):
    s = daily_series(data[0], "Tomato", "Kolar")["modal_price"]
    met, preds = evaluate(s, 30)
    assert len(preds) == 30 and preds.index.min() > s.dropna().index[-31] - pd.Timedelta(days=1)
    assert met["MAE"].notna().sum() >= 3


def test_anomalies_and_insights(data):
    ts = daily_series(data[0], "Tomato", "Kolar")
    an = detect_anomalies(ts)
    assert an["iforest_anomaly"].sum() > 0
    comp = all_components(data[0], data[1])
    lat = latest_risk(comp)
    ins = generate(data[0], lat, commodity_ranking(lat))
    assert all({"type", "text", "action", "level"} <= set(i) for i in ins)


def test_datagov_format_and_arrival_merge(tmp_path):
    """Two real records returned by data.gov.in resource 35985678 (format saved by scripts/fetch_datagov_history),
    merged with an AGMARKNET-style arrivals export for the same day/market."""
    f = tmp_path / "dg.csv"
    pd.DataFrame({"arrival_date": ["2006-08-06", "2006-08-08"], "commodity": "Tomato", "commodity_code": 78,
                  "district": "Bangalore", "grade": "FAQ", "market": "Ramanagara", "max_price": [400, 450],
                  "min_price": [300, 350], "modal_price": [350, 400], "state": "Karnataka", "variety": "Tomato",
                  "source": "data.gov.in AGMARKNET"}).to_csv(f, index=False)
    g = tmp_path / "arr.csv"
    pd.DataFrame({"Price Date": ["06 Aug 2006"], "District Name": ["Bangalore"], "Market Name": ["Ramanagara"],
                  "Commodity": ["Tomato"], "Variety": ["Tomato"], "Arrivals (Tonnes)": [12.5],
                  "Modal Price (Rs./Quintal)": [350]}).to_csv(g, index=False)
    raw = pd.concat([dc.read_price_csv(f), dc.read_price_csv(g)])
    out, _ = clean_prices(raw)
    assert len(out) == 2 and out["district"].eq("Bengaluru Urban").all()
    assert out.loc[out["date"] == "2006-08-06", "arrivals_tonnes"].iloc[0] == 12.5


def test_price_only_data_without_arrivals(data):
    """data.gov.in feed has no arrivals: risk must still compute from the other components."""
    p = data[0].assign(arrivals_tonnes=np.nan)
    comp = all_components(p, data[1])
    lat = latest_risk(comp)
    assert lat["risk_score"].notna().all() and lat["arrival_anomaly"].isna().all()
    generate(p, lat, commodity_ranking(lat))


def test_fetch_datagov_prices_parses_records(monkeypatch):
    class _Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"records": [{"state": "Karnataka", "district": "Bangalore",
                                 "market": "Binny Mill (F&V), Bangalore", "commodity": "Tomato",
                                 "variety": "Tomato", "arrival_date": "22/12/2026",
                                 "min_price": 1000, "max_price": 1200, "modal_price": 1100}]}

    monkeypatch.setattr("requests.get", lambda *a, **k: _Resp())
    df = dc.fetch_datagov_prices(api_key="test")
    assert len(df) == 1 and df.iloc[0]["commodity"] == "Tomato"
    assert list(df.columns) == dc.PRICE_COLS


def test_attach_arrivals_splits_district_total_across_markets():
    prices = pd.DataFrame({
        "date": ["2024-01-05", "2024-01-05", "2024-01-05"], "state": ["Karnataka"] * 3,
        "district": ["Kolar", "Kolar", "Mysuru"], "market": ["Kolar APMC", "Mulbagal APMC", "Mysuru APMC"],
        "commodity": ["Tomato"] * 3, "variety": ["Tomato"] * 3, "min_price": [1, 1, 1], "max_price": [2, 2, 2],
        "modal_price": [1, 1, 1], "arrivals_tonnes": np.nan, "source": ["x"] * 3,
    })
    arrivals = pd.DataFrame({"date": ["2024-01-05", "2024-01-05"], "district": ["Kolar", "Mysuru"],
                             "commodity": ["Tomato", "Tomato"], "arrivals_tonnes": [100.0, 30.0]})
    out = dc.attach_arrivals(prices, arrivals)
    assert out["arrivals_tonnes"].tolist() == [50.0, 50.0, 30.0]


def test_read_arrivals_csv(tmp_path):
    f = tmp_path / "arrivals.csv"
    pd.DataFrame({"date": ["2024-01-01"], "district": ["Kolar"], "commodity": ["Tomato"],
                  "arrivals_tonnes": [12.5]}).to_csv(f, index=False)
    out = dc.read_arrivals_csv(f)
    assert out.iloc[0]["arrivals_tonnes"] == 12.5 and "source" in out.columns
