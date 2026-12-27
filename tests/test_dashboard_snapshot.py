"""Regression checks for source selection, read isolation and cache freshness."""
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import pytest

from dashboard.components.snapshot import current_snapshot
from src import config
from src.utils.io import write_parquet


@pytest.fixture()
def processed(tmp_path, monkeypatch):
    monkeypatch.delenv("DASHBOARD_USE_SAMPLE", raising=False)
    directory = tmp_path / "processed"
    monkeypatch.setattr(config, "PROCESSED_DIR", directory)
    return directory


def test_concurrent_first_load_reads_bundled_files_without_staging(processed):
    def resolve(_):
        snapshot = current_snapshot()
        return snapshot.path("features", "parquet"), snapshot.summary()["as_of"]

    with ThreadPoolExecutor(max_workers=4) as workers:
        results = list(workers.map(resolve, range(20)))
    assert len(set(results)) == 1
    assert results[0][0] == config.SAMPLE_DIR / "features_sample.parquet"
    assert not processed.exists()


def test_stale_marker_does_not_select_partial_files(processed):
    processed.mkdir()
    (processed / ".sample_mode").touch()
    (processed / "features.parquet").write_bytes(b"partial legacy copy")
    snapshot = current_snapshot()
    assert snapshot.sample
    assert snapshot.directory == config.SAMPLE_DIR


def test_demo_does_not_modify_or_mix_local_data(processed, monkeypatch):
    processed.mkdir()
    local = processed / "features.parquet"
    local.touch()
    snapshot = current_snapshot()
    assert not snapshot.sample
    assert snapshot.summary() == {}
    assert snapshot.table("events").empty
    monkeypatch.setenv("DASHBOARD_USE_SAMPLE", "1")
    assert current_snapshot().sample
    assert local.read_bytes() == b""
    assert list(processed.iterdir()) == [local]


def test_different_sessions_do_not_mutate_cached_data(processed):
    snapshot = current_snapshot()
    first = snapshot.table("features", required=True)
    first.drop(columns="price", inplace=True)
    second = snapshot.table("features", required=True)
    pd.testing.assert_frame_equal(second, pd.read_parquet(config.SAMPLE_DIR / "features_sample.parquet"))


def test_atomic_pipeline_replacement_invalidates_cache(processed):
    processed.mkdir()
    (processed / "features.parquet").touch()
    path = processed / "events.parquet"
    snapshot = current_snapshot()
    write_parquet(pd.DataFrame({"event": ["A"]}), path)
    assert snapshot.table("events").event.tolist() == ["A"]
    write_parquet(pd.DataFrame({"event": ["B"]}), path)
    assert snapshot.table("events").event.tolist() == ["B"]
