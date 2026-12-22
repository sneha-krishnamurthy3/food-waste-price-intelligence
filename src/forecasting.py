"""Price forecasting with chronological hold-out and baseline comparison.

Models
- Naive (last value) and Seasonal-naive (same weekday last week): baselines.
- Holt-Winters ETS (damped additive trend, weekly seasonality): classic, interpretable.
- Gradient Boosting on lag features (recursive multi-step): captures non-linear lag effects.
The best model on the hold-out MAE is refit on all data for the future forecast.
Intervals: ± 1.96 · σ_h where σ_h is the hold-out error std scaled by √(h/H̄) (empirical, approximate).
"""
from __future__ import annotations
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

LAGS = [1, 2, 3, 7, 14, 21, 28]


def _prep(s: pd.Series) -> pd.Series:
    return s.asfreq("D").interpolate(limit=7).ffill().dropna()


def _naive(train, h):
    return np.repeat(train.iloc[-1], h)


def _snaive(train, h):
    return np.resize(train.iloc[-7:].values, h)


def _ets(train, h):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = ExponentialSmoothing(np.log(train.values), trend="add", damped_trend=True,
                                 seasonal="add", seasonal_periods=7).fit()
    return np.exp(m.forecast(h))


def _gbr(train, h):
    y = np.log(train)
    X = pd.concat({f"lag{l}": y.shift(l) for l in LAGS}, axis=1)
    X["doy_sin"], X["doy_cos"] = np.sin(2 * np.pi * y.index.day_of_year / 365), np.cos(2 * np.pi * y.index.day_of_year / 365)
    d = X.assign(y=y).dropna()
    m = GradientBoostingRegressor(n_estimators=200, max_depth=3, learning_rate=0.05, random_state=0)
    m.fit(d.drop(columns="y"), d["y"])
    hist = list(y.values)
    preds, idx = [], pd.date_range(y.index[-1] + pd.Timedelta(days=1), periods=h)
    for t in idx:
        row = [hist[-l] for l in LAGS] + [np.sin(2 * np.pi * t.day_of_year / 365), np.cos(2 * np.pi * t.day_of_year / 365)]
        p = m.predict(pd.DataFrame([row], columns=d.columns[:-1]))[0]
        preds.append(p)
        hist.append(p)
    return np.exp(preds)


MODELS = {"Naive (baseline)": _naive, "Seasonal naive (baseline)": _snaive,
          "Holt-Winters ETS": _ets, "Gradient Boosting (lags)": _gbr}


def evaluate(series: pd.Series, test_days: int = 30) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Chronological split: last `test_days` held out. Returns (metrics, test predictions)."""
    s = _prep(series)
    train, test = s.iloc[:-test_days], s.iloc[-test_days:]
    rows, preds = [], pd.DataFrame({"actual": test})
    for name, fn in MODELS.items():
        try:
            p = fn(train, test_days)
        except Exception as e:  # keep app alive if one model fails
            rows.append({"model": name, "MAE": np.nan, "RMSE": np.nan, "MAPE_%": np.nan, "note": str(e)[:80]})
            continue
        preds[name] = p
        rows.append({"model": name, "MAE": mean_absolute_error(test, p),
                     "RMSE": mean_squared_error(test, p) ** 0.5,
                     "MAPE_%": float(np.mean(np.abs((test - p) / test)) * 100), "note": ""})
    met = pd.DataFrame(rows)
    base = met.loc[met["model"].str.contains("baseline"), "MAE"].min()
    met["skill_vs_best_baseline_%"] = (1 - met["MAE"] / base) * 100
    return met.round(2), preds


def forecast(series: pd.Series, model: str, horizon: int = 30, test_err: pd.Series | None = None) -> pd.DataFrame:
    s = _prep(series)
    p = MODELS[model](s, horizon)
    idx = pd.date_range(s.index[-1] + pd.Timedelta(days=1), periods=horizon)
    sigma = float(test_err.std()) if test_err is not None and len(test_err) > 2 else float(s.diff().std() * np.sqrt(7))
    h = np.arange(1, horizon + 1)
    band = 1.96 * sigma * np.sqrt(h / (horizon / 2))
    return pd.DataFrame({"forecast": p, "lower": np.maximum(p - band, 0), "upper": p + band}, index=idx)
