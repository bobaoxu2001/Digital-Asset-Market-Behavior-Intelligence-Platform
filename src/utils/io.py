"""Parquet/CSV/JSON IO helpers."""
from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pandas as pd


@contextmanager
def atomic_output(path: Path) -> Iterator[Path]:
    """Stage beside the destination so readers see only complete files."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as staging:
        pending = Path(staging) / path.name
        yield pending
        if path.exists():
            pending.chmod(path.stat().st_mode & 0o777)
        pending.replace(path)


def write_parquet(df: pd.DataFrame, path: Path) -> None:
    with atomic_output(path) as pending:
        df.to_parquet(pending, index=False)


def read_parquet_safe(path: Path) -> pd.DataFrame:
    """Return DataFrame or empty DataFrame if file missing."""
    if not Path(path).exists():
        return pd.DataFrame()
    return pd.read_parquet(path)


def write_json(obj: Any, path: Path) -> None:
    with atomic_output(path) as pending, pending.open("w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, default=str)


def read_json_safe(path: Path) -> Any:
    if not Path(path).exists():
        return None
    with open(path, "r") as f:
        return json.load(f)
