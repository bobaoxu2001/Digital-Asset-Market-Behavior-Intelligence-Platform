"""Sentiment & Event Reaction page."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard.components.charts import lead_lag_chart, sentiment_corr_chart, sentiment_price_chart
from dashboard.components.insights import sentiment_takeaway
from dashboard.components.kpis import fmt_int, fmt_pct, fmt_signed, kpi_row
from dashboard.components.banner import render_sample_mode_banner
from dashboard.components.layout import apply_institutional_theme, render_analyst_takeaway, render_page_header, render_sidebar_context
from dashboard.components.snapshot import current_snapshot

st.set_page_config(page_title="Sentiment & Event Reaction", layout="wide")
apply_institutional_theme()
snapshot = current_snapshot()
render_sample_mode_banner(snapshot)
render_page_header(
    "Sentiment & Event Reaction",
    "Fear & Greed confirmation, rolling sentiment-return correlation, curated catalyst overlays, and event-window anatomy.",
)

with st.expander("Methodology note — how to read the lead-lag chart"):
    st.markdown(
        "The lead-lag chart shows the sample correlation between the daily change in the Fear & "
        "Greed Index and the asset's daily return shifted by `lag` days.\n\n"
        "- **Positive lag** would mean sentiment *leads* return (sentiment change at *t* correlates "
        "with return at *t+lag*).\n"
        "- **Negative lag** means sentiment *lags* return — sentiment is reacting to recent realized "
        "price action.\n\n"
        "The peak is a descriptive association for the selected asset. The number of paired "
        "observations may differ from the price chart because the archive contains longer history."
    )

feats = snapshot.table("features", required=True)
events = snapshot.table("events")
ll = snapshot.table("lead_lag")
es = snapshot.table("event_study")

all_assets = sorted(feats["asset"].unique())
render_sidebar_context(
    "Interpretation guardrail",
    [
        "Positive lag means sentiment leads returns; negative lag means sentiment reacts after returns.",
        "Event windows are descriptive reactions around dates, not causal estimates.",
        "Sample mode keeps charts reproducible and avoids live-news/API claims.",
    ],
)
with st.sidebar:
    asset = st.selectbox("Asset", [a for a in ["BTC", "ETH", "SOL"] if a in all_assets] + [a for a in all_assets if a not in ("BTC", "ETH", "SOL")])
    event_types = ["(all)"] + (sorted(events["event_type"].dropna().unique().tolist()) if not events.empty else [])
    selected_type = st.selectbox("Event type", event_types)
    selected = events
    if selected_type != "(all)":
        selected = events[events["event_type"] == selected_type]
    if not selected.empty:
        selected = selected.sort_values("date", ascending=False)
        choices = {
            f"{row.date.date()} · {row.event_name}": row
            for row in selected.itertuples(index=False)
        }
        focus_event = choices[st.selectbox("Focus event", list(choices))]
    else:
        focus_event = None

df = feats[feats["asset"] == asset].sort_values("date")
cur_fng = df.iloc[-1]
items = [
    ("Fear & Greed", fmt_int(cur_fng.get("sentiment_score"))),
    ("Sentiment label", str(cur_fng.get("sentiment_label", "—"))),
    ("7d sentiment shift", fmt_signed(cur_fng.get("sentiment_7d_change"), 0)),
]
correlations = ll[ll["asset"] == asset].dropna(subset=["corr", "lag"]) if not ll.empty else ll
if not correlations.empty:
    best = correlations.loc[correlations["corr"].abs().idxmax()]
    items.append(("Sentiment lead/lag (best |r|)", f"lag {int(best['lag'])}d  r={best['corr']:+.2f}"))
items.append(("Rolling corr 30d", fmt_signed(cur_fng.get("sentiment_return_corr_30d"))))
kpi_row(items)

if "sentiment_score" in df and df["sentiment_score"].notna().any():
    st.plotly_chart(sentiment_price_chart(feats, asset), width="stretch")
else:
    st.info("Sentiment history is unavailable for this asset.")
if "sentiment_return_corr_30d" in df and df["sentiment_return_corr_30d"].notna().any():
    st.plotly_chart(sentiment_corr_chart(feats, asset), width="stretch")

if focus_event is not None:
    st.subheader(f"Event reaction: {focus_event.event_name}")
    st.caption(
        f"{asset} · {focus_event.date.date()} · {focus_event.event_type}. "
        "Returns are cumulative log returns shown as percentages."
    )
    # Calendar coverage and the smaller daily chart snapshot can differ.
    ev = selected.merge(df[["date", "price"]], on="date", how="inner").dropna(subset=["price"])
    if ev.empty:
        st.info(
            f"No selected events overlap the {asset} chart from {df.date.min().date()} "
            f"to {df.date.max().date()}. Event reactions use the historical study."
        )
    else:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=df["date"], y=df["price"], mode="lines", name=f"{asset} Price", line=dict(color="white")))
        fig.add_trace(go.Scatter(
            x=ev["date"], y=ev["price"], mode="markers",
            marker=dict(size=10, color="#F6BD16", line=dict(color="white", width=1)),
            text=ev["event_name"], hovertemplate="%{text}<br>%{x|%Y-%m-%d}<extra></extra>",
            name="Events",
        ))
        fig.update_layout(template="plotly_dark", height=380, title=f"{asset}: events overlay", margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")

    sub = es
    if not es.empty:
        sub = es[
            (es["event_name"] == focus_event.event_name)
            & (es["event_type"] == focus_event.event_type)
            & (es["event_date"] == focus_event.date)
            & (es["asset"] == asset)
        ]
    if len(sub) != 1:
        st.info("No unique study result is available for this event and asset.")
    else:
        row = sub.iloc[0]
        cols = st.columns(3)
        cols[0].metric("[-1, +1] return", fmt_pct(row["ret_pre1_post1"]))
        cols[1].metric("[-3, +3] return", fmt_pct(row.get("ret_pre3_post3")))
        cols[2].metric("[-7, +7] return", fmt_pct(row.get("ret_pre7_post7")))
        cols = st.columns(3)
        cols[0].metric("[t, +3] return", fmt_pct(row["ret_t_t3"]))
        cols[1].metric("[t, +7] return", fmt_pct(row["ret_t_t7"]))
        cols[2].metric("Post-event drift [+3,+7]", fmt_pct(row.get("post_event_drift_3_7")))
        st.caption(f"Post/pre volatility ratio: {row['vol_ratio']:.2f}" if pd.notna(row["vol_ratio"]) else "Post/pre volatility ratio: N/A")

        if pd.isna(row.get("ret_pre3_post3")) or pd.isna(row.get("ret_pre7_post7")):
            st.caption("N/A means this window has no recorded return. It is excluded from comparisons.")

if not correlations.empty:
    st.caption(f"Peak correlation uses {fmt_int(best.get('n'))} paired observations.")
    st.plotly_chart(lead_lag_chart(correlations, asset), width="stretch")
else:
    st.info("No lead–lag estimates are available for this asset.")

render_analyst_takeaway(*sentiment_takeaway(feats, ll, asset))
