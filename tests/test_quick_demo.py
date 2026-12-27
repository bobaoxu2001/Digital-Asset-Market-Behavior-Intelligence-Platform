"""Keep the standalone demo in sync with the public sample, never local outputs."""
import json
import re

import pandas as pd
import pytest

from scripts.build_quick_demo import OUTPUT, SAMPLES, render


def test_quick_demo_reproducible_and_offline():
    html = OUTPUT.read_text(encoding="utf-8")
    assert html == render()
    assert len(html.encode()) < 100_000
    assert html.count("<dt>") == 7 and html.count("<svg ") == 4
    assert 'href="https://crypto-market-behavior.streamlit.app/"' in html
    assert not re.search(r'<(?:script|img|iframe|link)\b[^>]*\b(?:src|href)=|fetch\(|@import', html)


def test_quick_demo_preserves_the_observed_series():
    html = OUTPUT.read_text(encoding="utf-8")
    payload = json.loads(html.split('id="sample">', 1)[1].split("</script>", 1)[0])
    frame = pd.read_parquet(SAMPLES / "features_sample.parquet")
    for asset in ("BTC", "ETH", "SOL"):
        rows = frame[frame.asset == asset].sort_values("date")
        assert payload["dates"] == rows.date.dt.strftime("%Y-%m-%d").tolist()
        assert payload["price"][asset] == pytest.approx(rows.price.tolist(), abs=0.0001)
        assert payload["drawdown"][asset] == pytest.approx((100 * rows.drawdown).tolist(), abs=0.0001)
    btc = frame[frame.asset == "BTC"].sort_values("date")
    assert payload["regime"] == btc.regime.tolist()
    assert payload["breadth"] == pytest.approx((100 * btc.market_breadth_positive_7d).tolist(), abs=0.0001)
    assert payload["dispersion"] == pytest.approx((100 * btc.cross_asset_return_dispersion_30d).tolist(), abs=0.0001)
