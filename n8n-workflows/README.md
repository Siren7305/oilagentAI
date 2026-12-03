# Oil Agent n8n workflows

All three exports are statically checked against the local n8n `2.27.5` runtime, use built-in/LangChain node versions available in that image, contain no secret, and are deliberately inactive. Import them one at a time and do not activate anything until credentials are bound and manual smoke tests pass. The current local n8n has no Oil Agent workflow or credential imported; these source exports do not change that state.

The committed exports keep the generic Docker-network base URL `http://oil-app:8000`. When n8n runs on the VPS but the backend is reached through a separate HTTPS tunnel, render deployment copies without changing the source exports:

```powershell
node render-workflows.mjs --base-url https://BACKEND_TUNNEL_HOST --out C:\path\to\new-empty-output-directory
```

The renderer requires HTTPS, rejects credentials/query strings in the base URL, refuses to overwrite files, and never adds a token. Import the rendered copies and bind Header Auth in n8n. Do not commit the rendered directory if it contains a real tunnel hostname.

## Credentials to bind after import

Create these credentials in n8n, then replace the import placeholders through the credential picker:

- **Oil Agent Internal API** (`Header Auth`): header name `Authorization`; value `Bearer <same random value as OIL_INTERNAL_API_TOKEN>`. Used only for `http://oil-app:8000/internal/v1/*`.
- **Oil Agent Webhook Auth** (`Header Auth`): header name `Authorization`; value `Bearer <same random value as OIL_N8N_WEBHOOK_TOKEN>`. Used by the replay/chat webhook triggers.
- **Oil Agent Google Gemini API** (`Google Gemini(PaLM) API`): bind a working Gemini credential through the n8n credential picker. The export selects the stable `models/gemini-3.6-flash` name expected by the n8n node and does not include sampling overrides. This credential is the remaining runtime blocker on the current local n8n because no Oil Agent credential has been created there.

The credential IDs beginning with `REPLACE_` are labels, not credentials and not secrets. n8n will show the affected nodes as requiring credential selection until they are bound.

## Import and activation order

1. Run `node validate-workflows.mjs` locally.
2. Import `historical-rolling-replay.json`, keep it inactive, bind both Header Auth credentials, and run its Manual Trigger. The first internal forecast intentionally omits `batch_id` so the backend creates a real database batch; n8n then reuses the returned ID for all five rolling steps. Confirm five unique forecast runs occur in the exact order `forecast -> confirm persisted -> ingest actual -> settle`. The bootstrap request is idempotently repeated by step 1 and must not create a sixth run. The settled Brent actuals must be `71.59`, `70.46`, `69.24`, `68.53`, and `68.68` USD/barrel, matching the [official EIA daily table](https://www.eia.gov/dnav/pet/hist/RBRTED.htm).
3. Import `daily-live-forecast.json`, keep it inactive, and bind Internal API auth. Its Manual Trigger uses the same five-day gate as the schedule: when no successful fetch watermark exists it proceeds to EIA; when the watermark is younger than five complete calendar days it returns `skipped_not_due` and stops before every EIA, settlement, forecast/training, and news HTTP node. `no_new_data` is a successful EIA result only when neither Brent nor WTI added a row. When either benchmark is new, confirm settlement and forecasting use the benchmark-specific `latest_dates`, then verify that GDELT sources are persisted through `/internal/v1/news`.
4. Import `gemini-dashboard-assistant.json`, keep it inactive, bind Webhook/Internal API/Gemini credentials, then execute the test webhook. Confirm the response is strict JSON with `answer`, `report_sections`, optional `action`, citations, `as_of`, benchmark, source, disclaimer, `trace_id`, and a structured `error` when Gemini output is invalid.
5. Activate Gemini Assistant and Daily Live only after smoke tests. Activate Historical Replay too when the dashboard's **Chạy lại replay** button is enabled; manual executions work while it is inactive, but `/webhook/oil-agent-replay` does not.

Daily Live checks at 07:30 and 19:30 every day with cron `30 7,19 * * *` and workflow timezone `Asia/Ho_Chi_Minh`. The check itself never calls an external source. `Evaluate Five Day Refresh` compares the current time with `last_successful_fetch_at` in n8n workflow global static data; only the first check at or after five complete 24-hour periods enters `Ingest EIA Daily`. This gives a maximum scheduling delay of about 12 hours after the five-day threshold.

The success watermark is deliberately written only by `Record Successful Fetch`, which is reachable from two terminal success paths:

- `completed`: EIA added at least one benchmark row and settlement, both five-session forecasts, and the optional news handling all completed.
- `no_new_data`: the authenticated EIA ingest completed successfully but had no new Brent or WTI row, so no settlement or forecast/training was needed.

An HTTP error, invalid ingest response, settlement error, or forecast error stops before that node and therefore leaves the previous watermark unchanged; the next scheduled check retries. A not-due run returns `skipped_not_due`, including `last_successful_fetch_at`, `next_due_at`, and approximate `remaining_hours`, and also leaves the watermark unchanged. The backend remains responsible for market-holiday/no-actual decisions and idempotency.

n8n only persists workflow static-data changes for successful active trigger/webhook executions; editor/manual test executions do not provide a reliable persistence test. After activation, verify one scheduled execution writes `refresh_policy.last_successful_fetch_at`, then verify the next scheduled execution returns `skipped_not_due`. This design is appropriate for one low-frequency production workflow. If n8n is changed to queue mode with multiple workers or overlapping manual/scheduled executions, workflow static data is not a distributed lock; add external locking/persistence before relying on strict exactly-once fetch timing.

## Contract gates before activation

- Local Compose attaches `oil-app` to both `oil-agent-local` and the existing external `taskkit-n8n_default` network with alias `oil-app`. Recreating the Oil App service applies this attachment; it does not restart or modify the n8n service.
- From the n8n container/network, `http://oil-app:8000/health` must return `200`, and an authenticated call to `/internal/v1/agent/context` must return JSON. A host-only `127.0.0.1:8510` check does not prove this Docker-network path.
- For the split local-backend/VPS-n8n topology, perform the same checks against the rendered HTTPS tunnel URL from inside the VPS n8n container. Never put the bearer token in the URL; bind it only through the n8n Header Auth credential.
- Use `/webhook/oil-agent-replay` and `/webhook/oil-agent-gemini` in the backend environment. `deploy/.env.example` is the canonical example for those paths.
- The Gemini workflow uses only these authoritative model tools: `get_agent_context`, paginated `get_backtest_evidence`, `request_model_action`, and `get_model_action_status`. `get_recent_news_context` is optional and only supports externally sourced market context.
- `Validate Chat Request` preserves only a sanitized `workbench_run_id` and chart `view_state`; client-provided metrics/data context is never treated as authoritative. `get_agent_context` reads mapping, selected variables, generated feature manifest/importances, model metrics, price history, and model price forecasts from the backend.
- `get_agent_context` also sends the sanitized `benchmark` as `target`, so a WTI view cannot silently fall back to Brent. The normalizer emits `contract_version=oil-agent-agent-v1`; the backend rejects unversioned legacy webhook output and uses its deterministic, run-grounded fallback instead.
- `request_model_action` accepts only Logistic Regression, XGBoost, or LightGBM and creates an idempotent proposal. It never trains or publishes directly. The browser/user must confirm through the public confirmation endpoint before the backend reruns and publishes the selected model.
- Daily Live's five-day gate is before `Ingest EIA Daily`; the not-due branch is terminal. Its global static-data watermark contains timestamps/status/execution ID only and never stores EIA, Gemini, or internal API credentials.
- The current backend skips weekends but does not yet persist `skipped_market_holiday` for exchange holidays. Keep Daily Live inactive if that status is a hard release requirement.
- A successful static validator proves import structure, credential placeholders, three-attempt retry policy, endpoint paths, action confirmation wording, n8n `2.27.5` node versions, network declaration, and UTF-8 only. Credential binding, Gemini tool execution, webhook response shape, and nested AI-tool evidence still require manual n8n executions.

## Gemini Agent tool contract

- `GET /internal/v1/agent/context?workbench_run_id=<optional UUID>` returns the server-authoritative chart/model context. When the ID is omitted, the backend chooses the published active run.
- `GET /internal/v1/agent/backtest?workbench_run_id=<UUID>&offset=0&limit=50` returns paginated 80/20 row evidence.
- `POST /internal/v1/agent/actions` receives only `source_run_id`, one allowed `model_name`, a grounded `reason`, the workflow idempotency key, and `source=n8n_gemini`. Its result is a proposal requiring confirmation.
- `GET /internal/v1/agent/actions/{action_id}` returns authoritative proposal/run status. Gemini must use the exact ID returned by the backend.
- The response normalizer maps backend action states to the dashboard contract: `proposed` stays `proposed`, `running` becomes `confirming`, `completed` stays `completed`, and `failed` becomes `error`. Only `proposed` carries `confirmation_required=true`; the user confirms it through `POST /api/v1/agent/actions/{action_id}/confirm`.
