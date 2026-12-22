"""Generate high-resolution figures for the Food Waste and Price Intelligence report."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from src import data_collection as dc, preprocessing as pp, risk_scoring as rs, forecasting as fc, statistical_analysis as sa

OUT = Path("reports/figures")
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 8.5,
    "figure.dpi": 300,
})


def make_architecture_diagram():
    fig, ax = plt.subplots(figsize=(8.2, 4.8))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    boxes = [
        (0.5, 4.9, 9.0, 0.95, "#e3f1d8", "#2e7d32", "1. DATA SOURCES LAYER",
         "AGMARKNET Portal (CSV/XLS)  |  data.gov.in API (9ef84268)  |  IMD / Open-Meteo ERA5 Rainfall"),
        (0.5, 3.65, 9.0, 0.95, "#dbe9fb", "#1565c0", "2. DATA COLLECTION & PREPROCESSING (src/data_collection.py, src/preprocessing.py)",
         "Header Mapping  |  Alias Standardisation  |  Min/Max Midpoint Imputation  |  31-Day MAD Outlier Flagging"),
        (0.5, 2.4, 9.0, 0.95, "#fcefd9", "#ef6c00", "3. STATISTICAL ANALYSIS & EDA (src/statistical_analysis.py, src/eda.py)",
         "Moving Averages (7d/30d)  |  30d Log-Return Volatility  |  Seasonal Index  |  Spearman Weather Correlation"),
        (0.5, 1.15, 9.0, 0.95, "#ece4f7", "#6a1b9a", "4. PREDICTIVE ANALYTICS & EARLY WARNING (src/risk_scoring.py, src/forecasting.py)",
         "Isolation Forest (3% contam.)  |  5-Component Surplus Risk Score  |  Holt-Winters ETS & Gradient Boosting"),
        (0.5, 0.05, 9.0, 0.80, "#d9f1f4", "#00838f", "5. INTERACTIVE VISUALIZATION & OUTPUT (app.py, pages/*.py)",
         "9-Page Streamlit + Plotly Dashboard  |  CSV & Markdown Exports  |  Actionable Market Recommendations"),
    ]
    for x, y, w, h, fc_col, ec_col, title, sub in boxes:
        rect = mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.12",
                                       facecolor=fc_col, edgecolor=ec_col, linewidth=1.4)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center", fontweight="bold", fontsize=9.5, color="#111111")
        ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=8.2, color="#333333")

    for y_top, y_bot in [(4.85, 4.65), (3.60, 3.40), (2.35, 2.15), (1.10, 0.90)]:
        ax.annotate("", xy=(5.0, y_bot), xytext=(5.0, y_top),
                    arrowprops=dict(arrowstyle="-|>", color="#444444", lw=1.4))

    plt.tight_layout(pad=0.2)
    fig.savefig(OUT / "fig3_1_architecture.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_methodology_diagram():
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.2)
    ax.axis("off")

    nodes = [
        (0.3, 3.6, 2.7, 1.1, "#e8f5e9", "#2e7d32", "Raw Ingestion", "182,448 Price Rows\n134,447 Rain Rows\n(2015 - 2026)"),
        (3.65, 3.6, 2.7, 1.1, "#e3f2fd", "#1565c0", "Quality & Cleaning", "Date Parsing\nAlias Mapping\nDeduplication"),
        (7.0, 3.6, 2.7, 1.1, "#fff3e0", "#e65100", "Feature Engineering", "14d Arrival Ratio\n30d Log Volatility\n14d Rain Z-Score"),
        (0.3, 1.3, 2.7, 1.1, "#f3e5f5", "#6a1b9a", "Anomaly & Risk", "Isolation Forest\nWeighted Risk Score\n(Low/Mod/High)"),
        (3.65, 1.3, 2.7, 1.1, "#e0f7fa", "#00695c", "Price Forecasting", "Naive / S-Naive\nHolt-Winters ETS\nGradient Boosting"),
        (7.0, 1.3, 2.7, 1.1, "#fce4ec", "#ad1457", "Decision Support", "Spatial Arbitrage\nSurplus Alerts\nCSV/MD Reports"),
    ]
    for x, y, w, h, fc_col, ec_col, title, body in nodes:
        rect = mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.12",
                                       facecolor=fc_col, edgecolor=ec_col, linewidth=1.3)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h - 0.23, title, ha="center", va="center", fontweight="bold", fontsize=9.5, color=ec_col)
        ax.text(x + w / 2, y + 0.40, body, ha="center", va="center", fontsize=8.0, color="#222222")

    arrows = [
        ((3.05, 4.15), (3.60, 4.15)),
        ((6.40, 4.15), (6.95, 4.15)),
        ((8.35, 3.55), (8.35, 2.45)),
        ((6.95, 1.85), (6.40, 1.85)),
        ((3.60, 1.85), (3.05, 1.85)),
    ]
    # Actually flow top left -> top mid -> top right -> down to bottom left? Better: top row -> down to bottom row
    ax.annotate("", xy=(3.60, 4.15), xytext=(3.05, 4.15), arrowprops=dict(arrowstyle="-|>", color="#333", lw=1.3))
    ax.annotate("", xy=(6.95, 4.15), xytext=(6.40, 4.15), arrowprops=dict(arrowstyle="-|>", color="#333", lw=1.3))
    ax.annotate("", xy=(8.35, 2.45), xytext=(8.35, 3.55), arrowprops=dict(arrowstyle="-|>", color="#333", lw=1.3))
    ax.annotate("", xy=(3.05, 1.85), xytext=(3.60, 1.85), arrowprops=dict(arrowstyle="<-", color="#333", lw=1.3))
    ax.annotate("", xy=(6.40, 1.85), xytext=(6.95, 1.85), arrowprops=dict(arrowstyle="<-", color="#333", lw=1.3))
    # Add bottom-left to bottom-mid to bottom-right clearer flow: top right -> down to bottom-left via curved arrow
    for p in list(ax.texts):
        pass
    ax.text(5.0, 0.45, "Continuous Chronological Validation & Streamlit Interactive Filtering Loop",
            ha="center", va="center", fontsize=8.8, style="italic",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#f5f5f5", edgecolor="#999999"))

    plt.tight_layout(pad=0.2)
    fig.savefig(OUT / "fig4_1_methodology.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_data_charts():
    rp, rr = dc.load_raw_folder()
    prices, rep = pp.clean_prices(rp)
    rain = pp.clean_rain(rr)

    # Fig 5.1: 12-Year Monthly Modal Price Trajectory for Tomato, Onion, Potato (Bengaluru)
    sub = prices[(prices["market"] == "Bengaluru") & (prices["commodity"].isin(["Tomato", "Onion", "Potato"]))].copy()
    sub["month"] = sub["date"].dt.to_period("M").dt.to_timestamp()
    m_avg = sub.groupby(["month", "commodity"])["modal_price"].mean().unstack()

    fig, ax = plt.subplots(figsize=(8.0, 3.6))
    ax.plot(m_avg.index, m_avg["Tomato"], label="Tomato", color="#c62828", lw=1.4)
    ax.plot(m_avg.index, m_avg["Onion"], label="Onion", color="#6a1b9a", lw=1.4)
    ax.plot(m_avg.index, m_avg["Potato"], label="Potato", color="#ef6c00", lw=1.4)
    ax.set_title("Bengaluru APMC Monthly Mean Modal Prices (2015–2026)")
    ax.set_ylabel("Modal Price (INR / Quintal)")
    ax.set_xlabel("Year")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(frameon=True)
    plt.tight_layout()
    fig.savefig(OUT / "fig5_1_price_trends.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # Fig 5.2: Risk Validation Chart (Forward 14-day price vs 90d norm & arrival ratio by category)
    comp = rs.all_components(prices, rain)
    val = rs.validate(comp)
    order = ["Low", "Moderate", "High"]
    val = val.set_index("risk_category").reindex(order).reset_index()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.0, 3.2))
    colors = ["#2e7d32", "#f9a825", "#c62828"]
    ax1.bar(val["risk_category"], val["fwd_14d_price_vs_90d_norm_%"], color=colors, edgecolor="#333", width=0.55)
    ax1.axhline(0, color="#333", lw=0.8)
    ax1.set_title("Forward 14-Day Price vs 90-Day Norm (%)")
    ax1.set_ylabel("Price Deviation (%)")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)

    ax2.bar(val["risk_category"], val["fwd_14d_arrival_ratio"], color=colors, edgecolor="#333", width=0.55)
    ax2.axhline(1.0, color="#333", lw=0.8, linestyle="--")
    ax2.set_title("Forward 14-Day Arrival Ratio (vs Monthly Norm)")
    ax2.set_ylabel("Arrival Ratio")
    ax2.set_ylim(0.8, 1.25)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)

    plt.tight_layout()
    fig.savefig(OUT / "fig5_2_risk_validation.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # Fig 5.3: 30-Day Hold-Out Forecast Comparison for Tomato (Bengaluru)
    ts_tom = pp.daily_series(prices, "Tomato", "Bengaluru")["modal_price"].dropna()
    _, preds = fc.evaluate(ts_tom, test_days=30)
    fig, ax = plt.subplots(figsize=(8.0, 3.4))
    ax.plot(preds.index, preds["actual"], label="Actual Modal Price", color="#111111", lw=2.0)
    ax.plot(preds.index, preds["Gradient Boosting (lags)"], label="Gradient Boosting (lags)", color="#2e7d32", lw=1.6)
    ax.plot(preds.index, preds["Holt-Winters ETS"], label="Holt-Winters ETS", color="#1565c0", lw=1.3, linestyle="--")
    ax.plot(preds.index, preds["Seasonal naive (baseline)"], label="Seasonal Naive (baseline)", color="#888888", lw=1.2, linestyle=":")
    ax.set_title("30-Day Chronological Hold-Out Forecast: Tomato (Bengaluru APMC)")
    ax.set_ylabel("Modal Price (INR / Quintal)")
    ax.set_xlabel("Hold-Out Date")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(frameon=True, loc="best")
    fig.autofmt_xdate()
    plt.tight_layout()
    fig.savefig(OUT / "fig5_3_forecast_eval.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # Fig 5.4: Monthly Seasonal Price Index across Commodities
    sp = sa.seasonal_profile(prices)
    piv = sp.pivot(index="month", columns="commodity", values="modal_price_index")
    fig, ax = plt.subplots(figsize=(8.0, 3.4))
    for col, col_c in [("Tomato", "#c62828"), ("Onion", "#6a1b9a"), ("Potato", "#ef6c00"), ("Beans", "#2e7d32")]:
        if col in piv.columns:
            ax.plot(piv.index, piv[col], marker="o", markersize=4, label=col, color=col_c, lw=1.4)
    ax.axhline(1.0, color="#333", lw=0.9, linestyle="--")
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.set_title("Monthly Seasonal Modal Price Index (Month Mean / Annual Mean)")
    ax.set_ylabel("Seasonal Index")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(frameon=True)
    plt.tight_layout()
    fig.savefig(OUT / "fig5_4_seasonal_rain.png", bbox_inches="tight", dpi=300)
    plt.close(fig)
    print("All 6 figures generated successfully in reports/figures/")


if __name__ == "__main__":
    make_architecture_diagram()
    make_methodology_diagram()
    make_data_charts()
