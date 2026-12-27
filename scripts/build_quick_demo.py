"""Build a standalone, network-free overview from the two checked-in demo snapshots."""
from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "sample"
OUTPUT = ROOT / "quick-demo" / "index.html"
TEMPLATE = Path(__file__).with_name("quick_demo_template.html")
MAJORS = ("BTC", "ETH", "SOL")


def snapshot():
    summary = json.loads((SAMPLES / "behavior_summary_sample.json").read_text(encoding="utf-8"))
    columns = [
        "date", "asset", "price", "drawdown", "regime",
        "market_breadth_positive_7d", "cross_asset_return_dispersion_30d",
    ]
    frame = pd.read_parquet(SAMPLES / "features_sample.parquet", columns=columns)
    assets = sorted(frame.asset.unique())
    data = frame.set_index(["date", "asset"]).sort_index()
    if data.index.has_duplicates:
        raise ValueError("Expected one daily observation per asset")
    btc = data.xs("BTC", level="asset")
    dates = btc.index.strftime("%Y-%m-%d").tolist()
    if dates[-1] != summary["as_of"]:
        raise ValueError("The summary and chart snapshots must end on the same date")
    price, drawdown = {}, {}
    for symbol in MAJORS:
        rows = data.xs(symbol, level="asset").loc[btc.index]
        price[symbol] = rows.price.round(4).tolist()
        drawdown[symbol] = (100 * rows.drawdown).round(4).tolist()
    payload = {
        "dates": dates,
        "price": price,
        "drawdown": drawdown,
        "breadth": (100 * btc.market_breadth_positive_7d).round(4).tolist(),
        "dispersion": (100 * btc.cross_asset_return_dispersion_30d).round(4).tolist(),
        "regime": btc.regime.tolist(),
    }
    current = summary["per_asset"]["BTC"]
    metrics = [
        ("BTC regime", current["regime"]),
        ("BTC volatility", current["volatility_regime"].removesuffix(" volatility")),
        ("BTC 30d return", f'{current["ret_30d"]:+.1%}'),
        ("BTC drawdown", f'{current["drawdown"]:.1%}'),
        ("Fear & Greed", f'{summary["sentiment_score"]:.0f} / 100'),
        ("7d breadth", f'{summary["market_breadth_positive_7d"]:.1%}'),
        ("Liquidity stress", f'{summary["current_liquidity_stress_score"]:+.2f}'),
    ]
    count = len(assets)
    return payload, metrics, {
        "date": dates[-1],
        "universe": ", ".join(assets),
        "count": count,
        "advancers": round(summary["market_breadth_positive_7d"] * count),
        "sentiment": summary["sentiment_label"].lower(),
        "return": f'{current["ret_30d"]:+.1%}',
        "distance": f'{abs(current["drawdown"]):.1%}',
        "observations": len(dates),
    }


def render() -> str:
    payload, metrics, labels = snapshot()
    content = {key: escape(str(value)) for key, value in labels.items()}
    content["metrics"] = "\n".join(
        f"<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>" for label, value in metrics
    )
    content["payload"] = json.dumps(payload, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: content[m[1]], TEMPLATE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(render(), encoding="utf-8")
    print(f"Built {OUTPUT.relative_to(ROOT)}")
