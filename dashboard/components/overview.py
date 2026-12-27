"""Shared snapshot and historical charts for both overview entry points."""
from __future__ import annotations

import streamlit as st

from .kpis import fmt_int, fmt_pct, fmt_signed, kpi_row
from .layout import render_analyst_takeaway


def render_overview(snapshot) -> None:
    summary = snapshot.summary()
    st.subheader("Market State Snapshot")
    if summary.get("as_of"):
        label = "Bundled sample" if snapshot.sample else "Processed data"
        st.caption(f"{label} as of {summary['as_of']}")

    per = summary.get("per_asset", {})
    btc = per.get("BTC", {})
    items = [
        ("BTC regime", btc.get("regime", "—")),
        ("BTC vol regime", btc.get("volatility_regime", "—")),
        ("BTC 30d return", fmt_pct(btc.get("ret_30d"))),
        ("BTC drawdown", fmt_pct(btc.get("drawdown"))),
        ("Fear & Greed", fmt_int(summary.get("sentiment_score"))),
        ("Breadth 7d", fmt_pct(summary.get("market_breadth_positive_7d"))),
        ("Liq. stress", fmt_signed(summary.get("current_liquidity_stress_score"))),
    ]
    kpi_row(items)

    # Deliver a usable first screen before loading the chart stack.
    with st.spinner("Loading market history and charts…"):
        feats = snapshot.table("features", required=True)
        from dashboard.components.insights import overview_takeaway
        from dashboard.components.charts import (
            drawdown_chart,
            indexed_price_chart,
            market_breadth_chart,
            regime_timeline,
        )

    st.caption(
        "Filters apply to the charts. Breadth covers the full market. "
        "Snapshot metrics and the analyst takeaway use the latest available data."
    )
    all_assets = sorted(feats["asset"].unique())
    default_assets = [a for a in ["BTC", "ETH", "SOL"] if a in all_assets] or all_assets[:3]
    with st.sidebar:
        st.header("Filters")
        assets = st.multiselect("Assets", all_assets, default=default_assets, key="g_assets")
        date_min = feats["date"].min().date()
        date_max = feats["date"].max().date()
        dr = st.date_input("Date range", value=(date_min, date_max), min_value=date_min, max_value=date_max, key="g_dates")

    if not assets:
        st.info("Select at least one asset to view historical charts.")
        return
    if len(dr) != 2:
        st.info("Select both a start and an end date.")
        return

    start, end = dr
    window = feats[feats["date"].between(str(start), str(end))]
    sub = window[window["asset"].isin(assets)]
    if sub.empty:
        st.info("No observations for these assets in this range. Change the selection to view charts.")
        return

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(indexed_price_chart(sub, assets), width="stretch")
    with col2:
        st.plotly_chart(drawdown_chart(sub, assets), width="stretch")

    st.plotly_chart(market_breadth_chart(window), width="stretch")

    if (sub["asset"] == "BTC").any():
        st.plotly_chart(regime_timeline(sub, "BTC"), width="stretch")

    render_analyst_takeaway(*overview_takeaway(feats, summary))
