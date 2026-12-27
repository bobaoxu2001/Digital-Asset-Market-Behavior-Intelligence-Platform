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

from dashboard.components.overview import render_overview  # noqa: E402
from dashboard.components.layout import (  # noqa: E402
    apply_institutional_theme,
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

    render_sidebar_context(
        "Demo context",
        [
            "Dashboard reads a local snapshot without live API calls.",
            "Sample mode is disclosed explicitly so analysis is reproducible and not overstated.",
            "Use Strategy Insights, Sentiment, and Liquidity pages for the 3-minute interview story.",
        ],
    )
    render_overview(snapshot)
    render_demo_flow()

    st.markdown(
        "Use the left sidebar to switch pages: **Market Regime & Volatility**, "
        "**Sentiment & Event Reaction**, **Liquidity & DeFi Participation**, "
        "**On-chain Activity**, **Strategy Insights**."
    )


if __name__ == "__main__":
    main()
