# Deployment Guide

This document describes how to deploy the dashboard to Streamlit Community Cloud and how to operate the platform in local, demo, and production modes.

**Live deployment:** [crypto-market-behavior.streamlit.app](https://crypto-market-behavior.streamlit.app/)

The deployed app runs on the bundled sample parquet files in `data/sample/`. It does not call any API at runtime and does not require API secrets to render. API secrets are only needed if you regenerate processed data outside the Streamlit runtime (e.g. via `make ingest`).

### Runtime-mode banner

Every page selects one data directory for a render. The sidebar identifies bundled sample data. The home page shows the snapshot date and summary metrics before loading the chart libraries.

### On-chain page fallback

The On-chain Activity page defensively checks whether the loaded features parquet contains a non-trivial number of non-null on-chain rows for BTC or ETH. If both are absent (an unusual case, e.g. a hosted slice without on-chain coverage), the page renders a professional info panel instead of blank KPIs and charts, with reproduction instructions for the local pipeline.

---

## Local Modes

### Full mode

Runs the full ingestion pipeline, builds features and analysis tables, and launches the dashboard from live processed data.

```bash
pip install -r requirements.txt
cp .env.example .env
# Fill COINGECKO_API_KEY, ETHERSCAN_API_KEY, FRED_API_KEY in .env
make ingest && make features && make analysis
make dashboard
```

### Demo mode

Reads the bundled snapshot directly, even when local processed data exists. Leaves local outputs untouched. Requires no API keys and no network access.

```bash
make demo
```

This is the recommended path for a quick walkthrough or for verifying that the project runs end-to-end on a fresh machine.

---

## Streamlit Community Cloud Deployment

The dashboard is structured so that no code changes are required to deploy it on Streamlit Community Cloud.

### Steps

1. Push the repository to GitHub (already done at `https://github.com/bobaoxu2001/Digital-Asset-Market-Behavior-Intelligence-Platform`).
2. In Streamlit Community Cloud, click **New app** and select the repository and the `main` branch.
3. Set the **Main file path** to:
   ```
   dashboard/app.py
   ```
4. Set the **Python version** to `3.11`.
5. Click **Deploy**. The app only needs the packages in `dashboard/requirements.txt` beside the entry point. The root requirements include those packages and add offline analysis, ingestion and test tools.

### Snapshot selection and recovery

- `make demo` sets `DASHBOARD_USE_SAMPLE=1`. A fresh deployment also selects `data/sample/` when `data/processed/features.parquet` is absent. Dashboard sessions never stage sample files.
- A legacy `data/processed/.sample_mode` marker selects the bundled directory even after an interrupted copy. On an upgraded local checkout, regenerate and verify all processed outputs before removing that marker to use your own data.
- With an unmarked local features file, all tables come from the processed directory. If a required file is unreadable, restore it and click **Retry loading data**. Successful reads are cached by file identity, modification time and size. A replaced file is reloaded on the next render.
- To exercise every page and both recovery paths in a clean environment, install `dashboard/requirements.txt` and run `python -m scripts.check_dashboard` from the repository root.

### Security

- `.env` is local only. It is listed in `.gitignore` and must never be committed.
- API keys live exclusively in `.env` (local) or Streamlit secrets (cloud). They are never logged. The HTTP cache layer redacts query parameters that look like keys before logging.
- The CI workflow includes a guard step that fails the build if `.env` is ever committed or if known key fragments leak into tracked files.

---

## Running the dashboard headlessly

For containerized deployments or self-hosted servers:

```bash
streamlit run dashboard/app.py \
  --server.headless true \
  --server.port 8501 \
  --server.address 0.0.0.0
```

The dashboard reads local Parquet and JSON snapshots and never calls APIs live. This makes it safe to expose behind a reverse proxy without giving the dashboard process outbound network access.
