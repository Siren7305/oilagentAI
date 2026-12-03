# Oil Agent backend

FastAPI service for EIA ingestion, leakage-safe feature engineering, deterministic
forecasting, replay/live storage, dashboard aggregation and the n8n Gemini proxy.
It never creates demo market data. Without an EIA key it falls back to the official
EIA history workbooks on `www.eia.gov`.

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\pip install -e ".[test]"
$env:OIL_INTERNAL_API_TOKEN="local-test-token-change-me"
.venv\Scripts\uvicorn app.main:app --reload --port 8510
```

SQLite is the local/test default (`sqlite:///./oil_agent.db`). Production must set
`OIL_DATABASE_URL` to a dedicated PostgreSQL database. Tables are created safely at
startup; Alembic's initial revision is included for managed deployments:

```powershell
.venv\Scripts\alembic upgrade head
```

All environment variables and safe placeholders are listed in `.env.example`.
`OIL_INTERNAL_API_TOKEN` protects every `/internal/v1/*` route. If both Basic Auth
variables are configured, `/api/v1/*` also validates them; normally Caddy supplies
the public Basic Auth boundary. `GET /health` deliberately stays unauthenticated so
Docker can health-check the private bind.

The app proxies replay/chat requests to n8n. It sends
`Authorization: Bearer $OIL_N8N_WEBHOOK_TOKEN`. The Gemini key remains encrypted in
n8n Credential Store: when an authenticated user rotates it, Oil Agent keeps the
key only in request memory long enough to call Google's real Models API and PATCH
the existing `googlePalmApi` credential through the n8n Public API. Oil Agent stores
only a masked suffix, model, status, verification time, and a sanitized error. The
n8n API key itself is a server-only environment secret and is never returned to the
browser. Replay still returns `503` when its webhook is unavailable; chat has a
deterministic, database-backed fallback so customers can still ask about the latest
price, five-session forecast, model metrics, and 80/20 holdout. Every chat response
contains `runtime.route` and `runtime.verified`; only a contract-versioned n8n answer
is labelled `n8n_gemini`/verified. The server rebuilds chat context from its own
dashboard/workbench records before forwarding to n8n, rather than trusting numbers
supplied by the browser.

Gemini self-service endpoints use the same optional public Basic Auth boundary:

```text
GET  /api/v1/integrations/gemini       masked status only
PUT  /api/v1/integrations/gemini       JSON: {"api_key":"..."}
POST /api/v1/integrations/gemini/test  tests the credential stored in n8n
```

Set `OIL_N8N_API_URL`, a scoped `OIL_N8N_API_KEY` with `credential:read` and
`credential:update`, `OIL_GEMINI_CREDENTIAL_ID`, and `OIL_GEMINI_MODEL_NAME`.
The PUT path first verifies the supplied key with Google, then updates and tests
the fixed credential ID; it never creates arbitrary credentials from browser input.

Live data can be refreshed from the official EIA daily feed without a full
historical re-ingest:

```text
POST /api/v1/market/refresh                  JSON: benchmarks, lookback_days, run_forecast
```

The bounded refresh returns the latest observation date and, by default, a new
five-trading-session forecast for each selected benchmark. EIA is a daily source;
the UI therefore calls this near-real-time/daily freshness, not intraday tick data.

## Self-service data and model workbench

The public workbench routes use the same optional Basic Auth boundary as the
dashboard. They never accept a remote URL; customers upload a local CSV/XLSX file
(10 MiB and 50,000 rows by default), preview data quality, confirm a canonical
mapping, and start a synchronous CPU training run:

```text
GET  /api/v1/workbench/schema
POST /api/v1/workbench/preview                  multipart field: file
POST /api/v1/workbench/train                    JSON: dataset_id, mapping, config
GET  /api/v1/workbench/runs?limit=50
GET  /api/v1/workbench/datasets/{dataset_id}
GET  /api/v1/workbench/runs/{run_id}
GET  /api/v1/workbench/runs/{run_id}/export?format=json|csv|html
```

The canonical minimum is `date` plus `brent_close` or `wti_close`, according to
the configured target. Optional inputs are `dxy_close`, `gold_close`, `vix_close`,
`sp500_close`, `us10y_yield`, and the other oil benchmark. The Brent-WTI spread is
derived when both closes exist. ATR is only enabled when the corresponding
`*_high` and `*_low` columns are mapped; otherwise the result contains an explicit
warning and no fabricated range.

Each horizon T+1 through T+5 is evaluated with ordered walk-forward splits using
Logistic Regression, XGBoost and LightGBM. The three are reported side by side and
are never ranked against each other: on a test partition of a few hundred rows the
gap between them sits inside the sampling error, so naming a winner would report
noise. One of them - Logistic Regression, the only one that publishes coefficients
and p-values - is shown by default and the reader can switch. The persisted run includes
the source SHA-256, mapping, full model configuration, cutoff, per-horizon metrics,
model probabilities and forecasts so an export can be reproduced later. Completed
run/active-run responses also include a bounded `dataset_summary` (columns,
preview, quality, mapping and date range), allowing the browser to restore the
last upload and training controls after a refresh without another upload.

The workbench also reports a chronological train/test holdout. By default, the
first 80% of usable rows are fitted and the final 20% are kept untouched for
comparison; clients may send `train_ratio` and `test_ratio` (must add to 1.0) in
the training config. The response exposes `train_test_split` with row counts and
directional-accuracy, F1, AUC and Accuracy metrics for each model. This is a
direction check, not an exact price guarantee.

Upload limits can be adjusted with `OIL_WORKBENCH_MAX_UPLOAD_BYTES` and
`OIL_WORKBENCH_MAX_ROWS`.

For each requested horizon the persisted run also includes compact diagnostics
for the report-style charts: class balance, feature distributions, correlation
heatmap, ROC curve, confusion matrix, feature importance, and Precision, Recall,
Specificity and Balanced Accuracy alongside the three model metrics.
