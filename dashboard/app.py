"""Digital Asset Market Behavior Intelligence Platform - Streamlit entry point.

Reads a local or bundled snapshot. No live API calls.
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Ensure repo root is on sys.path when running via `streamlit run dashboard/app.py`
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard.components.kpis import fmt_int, fmt_pct, fmt_signed, kpi_row  # noqa: E402
from dashboard.components.layout import (  # noqa: E402
    apply_institutional_theme,
    render_analyst_takeaway,
    render_demo_flow,
    render_page_header,
    render_sidebar_context,
)
from dashboard.components.banner import render_sample_mode_banner  # noqa: E402
from dashboard.components.snapshot import current_snapshot  # noqa: E402

st.set_page_config(
    page_title="Digital Asset Market Behavior Intelligence",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main():
    apply_institutional_theme()
    snapshot = current_snapshot()
    render_sample_mode_banner(snapshot)
    render_page_header(
        "Digital Asset Market Behavior Intelligence Platform",
        "An institutional-style research terminal for crypto market behavior: price, realized volatility, "
        "liquidity stress, DeFi participation, sentiment confirmation, on-chain activity, and event reactions.",
        "What If Capital role-aligned portfolio project",
    )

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

    # Sidebar global filters
    all_assets = sorted(feats["asset"].unique())
    default_assets = [a for a in ["BTC", "ETH", "SOL"] if a in all_assets] or all_assets[:3]
    render_sidebar_context(
        "Demo context",
        [
            "Dashboard reads a local snapshot without live API calls.",
            "Sample mode is disclosed explicitly so analysis is reproducible and not overstated.",
            "Use Strategy Insights, Sentiment, and Liquidity pages for the 3-minute interview story.",
        ],
    )
    with st.sidebar:
        st.header("Filters")
        assets = st.multiselect("Assets", all_assets, default=default_assets, key="g_assets")
        date_min = feats["date"].min().date()
        date_max = feats["date"].max().date()
        dr = st.date_input("Date range", value=(date_min, date_max), min_value=date_min, max_value=date_max, key="g_dates")

    if isinstance(dr, tuple) and len(dr) == 2:
        start, end = dr
    else:
        start, end = date_min, date_max

    sub = feats[(feats["asset"].isin(assets)) & (feats["date"] >= str(start)) & (feats["date"] <= str(end))]

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(indexed_price_chart(sub, assets), width="stretch")
    with col2:
        st.plotly_chart(drawdown_chart(sub, assets), width="stretch")

    st.plotly_chart(market_breadth_chart(sub), width="stretch")

    if "BTC" in assets:
        st.plotly_chart(regime_timeline(sub, "BTC"), width="stretch")

    render_analyst_takeaway(*overview_takeaway(feats, summary))

    render_demo_flow()

    st.markdown(
        "Use the left sidebar to switch pages: **Market Regime & Volatility**, "
        "**Sentiment & Event Reaction**, **Liquidity & DeFi Participation**, "
        "**On-chain Activity**, **Strategy Insights**."
    )


if __name__ == "__main__":
    main()
