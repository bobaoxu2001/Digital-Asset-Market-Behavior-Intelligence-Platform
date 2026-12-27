"""Executive Overview page - duplicates app.py landing for clearer navigation."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard.components.banner import render_sample_mode_banner
from dashboard.components.overview import render_overview
from dashboard.components.layout import (
    apply_institutional_theme,
    render_demo_flow,
    render_page_header,
    render_sidebar_context,
)
from dashboard.components.snapshot import current_snapshot

st.set_page_config(page_title="Executive Overview", layout="wide")
apply_institutional_theme()
snapshot = current_snapshot()
render_sample_mode_banner(snapshot)
render_page_header(
    "Executive Overview",
    "A first-screen market read: regime, drawdown, sentiment, cross-asset participation, and liquidity stress.",
)


render_sidebar_context(
    "How to read this page",
    [
        "Breadth shows whether the move is broad risk-on/risk-off or isolated asset behavior.",
        "Liquidity stress combines DeFi TVL and stablecoin contraction; +1.5 is the stress threshold.",
        "The page is descriptive and uses only processed parquet loaded at runtime.",
    ],
)
render_overview(snapshot)
render_demo_flow()
