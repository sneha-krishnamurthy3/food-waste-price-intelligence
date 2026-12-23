"""Smoke test: every dashboard page renders without exceptions on the sample data."""
import pytest
from streamlit.testing.v1 import AppTest

PAGES = ["overview", "vegetables", "fruits", "commodity_intelligence", "surplus_risk", "price_forecasting",
         "weather_analysis", "market_comparison", "insights", "data_quality", "sql_explorer", "about"]


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page):
    at = AppTest.from_file("../app.py", default_timeout=600).run()
    at.switch_page(f"pages/{page}.py").run()
    assert not at.exception, [e.value for e in at.exception]
