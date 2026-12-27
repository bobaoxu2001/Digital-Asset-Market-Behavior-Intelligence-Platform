"""Read one consistent, read-only source per Streamlit render."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from src import config
from src.utils.demo_data import SAMPLE_MARKER_NAME


@st.cache_data(max_entries=16, show_spinner=False)
def _read_table(path: Path, version: tuple[int, int, int]):
    # The stat signature is part of the cache key, including after atomic replacement.
    # Only single-file snapshots are supported. Avoid loading the dataset scanner.
    import pyarrow.parquet as pq

    with pq.ParquetFile(path) as source:
        frame = source.read().to_pandas()
    if frame.empty:
        raise ValueError("empty snapshot")
    return frame


def _unavailable(name: str) -> None:
    st.error(f"Could not read {name}. Retry after the snapshot is available.")
    # Pressing a Streamlit button re-executes the page. No busy retry loop.
    st.button("Retry loading data", key="retry_snapshot")
    st.stop()


@dataclass(frozen=True)
class Snapshot:
    directory: Path
    sample: bool

    def path(self, name: str, suffix: str) -> Path:
        return self.directory / f"{name}{'_sample' if self.sample else ''}.{suffix}"

    def summary(self) -> dict:
        # The small JSON summary can render before pandas, Arrow and Plotly import.
        path = self.path("behavior_summary", "json")
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(value, dict):
                assets = value.get("per_asset", {})
                if isinstance(assets, dict) and isinstance(assets.get("BTC", {}), dict):
                    return value
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            pass
        st.warning("Snapshot summary unavailable. The market charts remain available.")
        return {}

    def table(self, name: str, *, required: bool = False):
        import pandas as pd
        from pyarrow import ArrowException

        path = self.path(name, "parquet")
        try:
            info = path.stat()
            frame = _read_table(path, (info.st_ino, info.st_mtime_ns, info.st_size))
            if name == "features" and not {"asset", "date", "price", "drawdown", "regime"} <= set(frame):
                raise ValueError("incomplete feature schema")
            return frame
        except FileNotFoundError:
            if not required:
                return pd.DataFrame()
        except (OSError, ValueError, ArrowException):
            if not required:
                st.warning(f"{name} is unavailable for this snapshot.")
                return pd.DataFrame()
        _unavailable(path.name)


def current_snapshot() -> Snapshot:
    """Ignore incomplete legacy sample copies; never mix local and sample files."""
    processed = config.PROCESSED_DIR
    use_sample = (
        os.getenv("DASHBOARD_USE_SAMPLE") == "1"
        or not (processed / "features.parquet").is_file()
        or (processed / SAMPLE_MARKER_NAME).is_file()
    )
    return Snapshot(config.SAMPLE_DIR if use_sample else processed, use_sample)
