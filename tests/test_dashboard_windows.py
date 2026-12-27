"""Regression checks for selected date windows, single observations and chart baselines."""
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard.components.charts import asset_rotation_chart, regime_timeline
from dashboard.components.kpis import fmt_pct
from src import config


def test_rotation_starts_at_100_and_compounds_only_subsequent_returns():
    rows = pd.DataFrame({
        "date": pd.to_datetime(["2026-01-01", "2026-01-02"] * 2),
        "asset": ["BTC", "BTC", "UNI", "UNI"],
        "daily_return": [0.13, -0.12, 0.18, 0.02],
    })
    majors, defi = asset_rotation_chart(rows).data
    assert list(majors.y) == pytest.approx([100, 88])
    assert list(defi.y) == pytest.approx([100, 102])


def test_timeline_shows_single_days_and_leaves_gaps_unshaded():
    rows = pd.DataFrame({
        "date": pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-04"]),
        "asset": ["BTC"] * 3,
        "regime": ["Neutral", "Calm", "Calm"],
        "price": [100, 95, 97],
    })
    first, second, third = regime_timeline(rows, "BTC").layout.shapes
    day = pd.Timedelta(days=1)
    assert first.x1 - first.x0 == second.x1 - second.x0 == third.x1 - third.x0 == day
    assert first.x1 == second.x0
    assert third.x0 - second.x1 == day
    assert regime_timeline(rows.head(1), "BTC").data[0].mode == "markers"


def test_historical_regime_metrics_matrix_and_takeaway_follow_selection(monkeypatch):
    monkeypatch.setenv("DASHBOARD_USE_SAMPLE", "1")
    data = pd.read_parquet(config.SAMPLE_DIR / "features_sample.parquet")
    btc = data[data.asset == "BTC"].sort_values("date")
    row = btc.iloc[30]
    day = row.date.date()
    assert fmt_pct(row.drawdown) != fmt_pct(btc.iloc[-1].drawdown)
    page = config.ROOT / "dashboard/pages/2_Market_Regime_and_Volatility.py"
    app = AppTest.from_file(str(page), default_timeout=60).run()
    app.date_input[0].set_value((day, day)).run()
    assert not app.exception
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["Current drawdown"] == fmt_pct(row.drawdown)
    assert metrics["BTC dominant regime"] == row.regime
    assert metrics["Regime transitions"] == "0"
    assert app.dataframe[0].value.to_numpy().sum() == 1
    assert any(f"On {day}, BTC was in {row.regime}" in m.value for m in app.markdown)
    app.date_input[0].set_value((day,)).run()
    assert not app.exception and not app.metric
    assert any("end date" in m.value for m in app.main.info)


@pytest.mark.parametrize("page", ["app.py", "pages/1_Executive_Overview.py", "pages/2_Market_Regime_and_Volatility.py"])
def test_empty_asset_selection_explains_how_to_restore_charts(monkeypatch, page):
    monkeypatch.setenv("DASHBOARD_USE_SAMPLE", "1")
    app = AppTest.from_file(str(config.ROOT / "dashboard" / page), default_timeout=60).run()
    app.multiselect[0].set_value([]).run()
    assert not app.exception and not app.get("plotly_chart")
    assert any("Select at least one asset" in m.value for m in app.main.info)
