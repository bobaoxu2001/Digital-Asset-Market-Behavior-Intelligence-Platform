"""Distinguish missing observations, genuine zeros and the archived event study."""
import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard.components.kpis import fmt_pct
from src import config
from src.analysis.event_study import _ret_between, impact_by_type, impact_scores, study_event


def sample(name):
    return pd.read_parquet(config.SAMPLE_DIR / f"{name}_sample.parquet")


def test_a_shorter_window_must_not_be_relabeled_as_a_seven_day_return():
    event = pd.Timestamp("2025-05-07")
    prices = pd.DataFrame({"date": pd.date_range(event, periods=8), "price": np.arange(100, 108)})
    assert _ret_between(prices, event, 0, 7) == pytest.approx(np.log(107 / 100))
    for incomplete in (prices.iloc[1:], prices.iloc[:-1], pd.concat([prices, prices.iloc[:1]])):
        assert np.isnan(_ret_between(incomplete, event, 0, 7))
    for invalid in (0, -2, np.inf, np.nan):
        bad = prices.astype({"price": float})
        bad.loc[0, "price"] = invalid
        assert np.isnan(_ret_between(bad, event, 0, 7))


def test_volatility_ratio_requires_complete_daily_windows():
    prices = pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=16),
        "price": np.arange(100, 116),
        "asset": "BTC",
        "volume": 100,
        "log_return": np.arange(16) / 100,
    })
    event = pd.Series({"date": prices.date[6], "event_type": "CPI", "event_name": "Test", "severity": 1})
    empty = pd.DataFrame()
    complete = study_event(event, prices, empty, empty, empty)
    assert complete["vol_ratio"] == pytest.approx(1)
    partial = study_event(event, prices.drop(index=8), empty, empty, empty)
    assert np.isnan(partial["vol_ratio"])
    assert np.isfinite(partial["ret_t_t7"])


def test_missing_components_do_not_dilute_the_mean_or_hide_genuine_zero():
    rows = pd.DataFrame({
        "asset": "BTC",
        "event_type": "CPI",
        "vol_ratio": [1, 1.2, np.nan, 1.4, np.inf, -1],
        "ret_t_t7": [0, -0.1, 0.3, np.nan, 0.2, 0.4],
    })
    rows["impact_score"] = impact_scores(rows)
    assert rows.impact_score[:2].tolist() == pytest.approx([0, 0.3])
    assert rows.impact_score[2:].isna().all()
    assert impact_by_type(rows).BTC.iloc[0] == pytest.approx(0.15)


def test_archive_matches_all_calendar_events_assets_and_displayed_scores():
    study = sample("event_study")
    events = sample("events").rename(columns={"date": "event_date"})
    expected = events.merge(sample("features")[["asset"]].drop_duplicates(), how="cross")
    keys = ["event_date", "event_type", "event_name", "asset", "severity"]
    assert len(study) == len(expected) == 414
    assert len(study.merge(expected, on=keys, validate="one_to_one")) == 414
    assert study.impact_score.notna().all()
    np.testing.assert_allclose(impact_scores(study), study.impact_score)
    np.testing.assert_allclose(study.post_event_drift_3_7, study.ret_t_t7 - study.ret_t_t3)
    table = impact_by_type(study)
    pd.testing.assert_frame_equal(table, sample("event_study_typeasset"), check_names=False)
    scores = study.groupby("event_type").impact_score.mean()
    assert scores.idxmax() == "Protocol Upgrade" and scores.max() == pytest.approx(1.438901, abs=1e-6)


def test_event_selection_follows_type_and_asset_and_explains_coverage(monkeypatch):
    monkeypatch.setenv("DASHBOARD_USE_SAMPLE", "1")
    path = config.ROOT / "dashboard/pages/3_Sentiment_and_Event_Reaction.py"
    app = AppTest.from_file(str(path), default_timeout=45).run()
    assert not app.exception
    assert any("No selected events overlap" in m.value for m in app.main.info)
    assert dict((m.label, m.value) for m in app.metric)["[t, +7] return"] == "+6.5%"
    app.selectbox[1].select("CPI").run()
    app.selectbox[0].select("ETH").run()
    assert not app.exception
    study = sample("event_study")
    rows = study[(study.event_type == "CPI") & (study.asset == "ETH")].sort_values("event_date", ascending=False)
    assert app.selectbox[2].options == [f"{r.event_date.date()} · {r.event_name}" for r in rows.itertuples()]
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["[t, +7] return"] == fmt_pct(rows.iloc[0].ret_t_t7)
    assert metrics["[-7, +7] return"] == "N/A"


@pytest.mark.parametrize("page", ["3_Sentiment_and_Event_Reaction.py", "6_Strategy_Insights.py"])
def test_optional_tables_can_be_missing_without_losing_other_charts(page, tmp_path, monkeypatch):
    monkeypatch.delenv("DASHBOARD_USE_SAMPLE", raising=False)
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    features = sample("features")
    features["sentiment_score"] = np.nan
    features.to_parquet(tmp_path / "features.parquet")
    path = config.ROOT / "dashboard/pages" / page
    app = AppTest.from_file(str(path), default_timeout=45).run()
    assert not app.exception and not app.error and app.main.info and app.get("plotly_chart")
    if page.startswith("3"):
        assert app.metric[0].value == "N/A"
