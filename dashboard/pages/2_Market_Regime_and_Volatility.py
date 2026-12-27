"""Market Regime & Volatility page."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard.components.charts import drawdown_chart, regime_distribution, regime_timeline, vol_chart
from dashboard.components.insights import regime_stats, regime_takeaway
from dashboard.components.kpis import fmt_pct, kpi_row
from dashboard.components.banner import render_sample_mode_banner
from dashboard.components.layout import apply_institutional_theme, render_analyst_takeaway, render_page_header, render_sidebar_context
from dashboard.components.snapshot import current_snapshot

st.set_page_config(page_title="Market Regime & Volatility", layout="wide")
apply_institutional_theme()
snapshot = current_snapshot()
render_sample_mode_banner(snapshot)
render_page_header(
    "Market Regime & Volatility",
    "Rule-based market-state classification with realized-volatility percentile, drawdown, and transition diagnostics.",
)

feats = snapshot.table("features", required=True)
all_assets = sorted(feats["asset"].unique())
default_assets = [a for a in ["BTC", "ETH", "SOL"] if a in all_assets] or all_assets[:3]
render_sidebar_context(
    "Regime method",
    [
        "Labels use explicit precedence: Event-driven, Liquidity Stress, Risk-off, On-chain Activity Spike, Momentum, Calm, Neutral.",
        "Volatility regime uses trailing realized-volatility percentile, not future returns.",
        "Transition counts are monitoring diagnostics, not predictive model outputs.",
    ],
)
with st.sidebar:
    assets = st.multiselect("Assets", all_assets, default=default_assets)
    asset_focus = st.selectbox("Focus asset", assets if assets else all_assets, index=0)
    date_min, date_max = feats["date"].min().date(), feats["date"].max().date()
    dr = st.date_input("Date range", value=(date_min, date_max), min_value=date_min, max_value=date_max)
if not assets:
    st.info("Select at least one asset to view its regime history.")
    st.stop()
if len(dr) != 2:
    st.info("Select both a start and an end date.")
    st.stop()

start, end = dr
sub = feats[feats["asset"].isin(assets) & feats["date"].between(str(start), str(end))]
g = sub[sub["asset"] == asset_focus].sort_values("date")
if g.empty:
    st.info(f"No observations for {asset_focus} in this range. Choose another asset or date range.")
    st.stop()

latest = g.iloc[-1]
recent = g.tail(90)
top_regime, transitions = regime_stats(recent)
st.caption(
    f"{asset_focus} as of {latest['date'].date()}. Dominant regime and transitions use the last "
    f"{len(recent)} selected observation(s). Rolling indicators include prior history."
)
items = [
    (f"{asset_focus} dominant regime", top_regime),
    ("Regime transitions", str(transitions)),
    ("Volatility regime", str(latest.get("volatility_regime", "N/A"))),
    ("Current 30d vol", fmt_pct(latest.get("rolling_30d_volatility"))),
    ("Current drawdown", fmt_pct(latest.get("drawdown"))),
    ("Rebound from 30d low", fmt_pct(latest.get("rebound_from_30d_low"))),
]
kpi_row(items)

col1, col2 = st.columns(2)
with col1:
    st.plotly_chart(vol_chart(sub, asset_focus), width="stretch")
with col2:
    st.plotly_chart(drawdown_chart(sub, assets), width="stretch")

st.plotly_chart(regime_timeline(sub, asset_focus), width="stretch")
st.plotly_chart(regime_distribution(sub, assets), width="stretch")

gtail = g.tail(365)
st.subheader(f"{asset_focus} transition matrix · last {len(gtail)} selected observation(s)")
transitions_df = pd.crosstab(gtail["regime"], gtail["regime"].shift(-1).fillna("(end)"))
st.dataframe(transitions_df, width="stretch")

render_analyst_takeaway(*regime_takeaway(sub, asset_focus))
