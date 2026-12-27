"""Label the exact source used by the current page."""
import streamlit as st

from dashboard.components.snapshot import Snapshot


def render_sample_mode_banner(snapshot: Snapshot) -> None:
    if snapshot.sample:
        st.sidebar.info(
            "**Runtime mode: bundled sample data.** "
            "No API calls are made at dashboard runtime. "
            "Run `make ingest && make features && make analysis` locally for fresh data."
        )
