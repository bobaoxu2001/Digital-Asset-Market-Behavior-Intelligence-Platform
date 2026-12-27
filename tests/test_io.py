import logging
from unittest.mock import Mock

import pandas as pd
import pytest

from src.utils import cache, io
from src.utils.logging import _SecretFilter


def test_failed_serialization_preserves_last_snapshot(tmp_path):
    path = tmp_path / "data.json"
    io.write_json({"day": 1}, path)
    broken = []
    broken.append(broken)
    with pytest.raises(ValueError):
        io.write_json(broken, path)
    assert io.read_json_safe(path) == {"day": 1}
    assert list(tmp_path.iterdir()) == [path]


def test_parquet_roundtrip(tmp_path):
    path = tmp_path / "daily" / "values.parquet"
    frame = pd.DataFrame({"id": [1, 2]})
    io.write_parquet(frame, path)
    pd.testing.assert_frame_equal(io.read_parquet_safe(path), frame)


def test_cache_failure_does_not_discard_valid_response(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "RAW_DIR", tmp_path)
    response = Mock(status_code=200)
    response.json.return_value = {"count": 2}
    monkeypatch.setattr(cache.requests, "get", Mock(return_value=response))
    monkeypatch.setattr(cache, "write_json", Mock(side_effect=PermissionError))
    assert cache.http_get_json("https://example.invalid") == {"count": 2}


def test_mask_api_keys_in_log_arguments():
    record = logging.LogRecord("test", 20, "", 0, "Error at %s", ("?api_key=private&x=1",), None)
    _SecretFilter().filter(record)
    assert record.getMessage() == "Error at ?api_key=***&x=1"


def test_config_import_does_not_create_directories(monkeypatch):
    import runpy
    from pathlib import Path

    monkeypatch.setattr("dotenv.load_dotenv", Mock())
    create = Mock(side_effect=PermissionError)
    monkeypatch.setattr(Path, "mkdir", create)
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "src" / "config.py"))
    create.assert_not_called()
