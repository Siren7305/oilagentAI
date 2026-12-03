import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const files = [
  "historical-rolling-replay.json",
  "daily-live-forecast.json",
  "gemini-dashboard-assistant.json",
  "openai-dashboard-assistant.json",
  "groq-dashboard-assistant.json",
];

const workflows = new Map();

function nodeMap(workflow) {
  return new Map(workflow.nodes.map((node) => [node.name, node]));
}

function hasEdge(workflow, from, to, output = undefined) {
  const groups = workflow.connections[from]?.main ?? [];
  const selected = output === undefined ? groups : [groups[output] ?? []];
  return selected.flat().some((edge) => edge.node === to && edge.type === "main");
}

for (const file of files) {
  const fullPath = path.join(here, file);
  const text = fs.readFileSync(fullPath, "utf8");
  const workflow = JSON.parse(text);
  workflows.set(file, workflow);

  assert.equal(workflow.active, false, `${file}: workflow must be inactive`);
  assert.equal(workflow.settings?.timezone, "Asia/Ho_Chi_Minh", `${file}: timezone mismatch`);
  assert.ok(Array.isArray(workflow.nodes) && workflow.nodes.length > 0, `${file}: no nodes`);

  const names = workflow.nodes.map((node) => node.name);
  const ids = workflow.nodes.map((node) => node.id);
  assert.equal(new Set(names).size, names.length, `${file}: duplicate node name`);
  assert.equal(new Set(ids).size, ids.length, `${file}: duplicate node id`);

  for (const [source, outputs] of Object.entries(workflow.connections)) {
    assert.ok(names.includes(source), `${file}: connection source ${source} is missing`);
    for (const group of Object.values(outputs)) {
      for (const branch of group) {
        for (const edge of branch ?? []) {
          assert.ok(names.includes(edge.node), `${file}: connection target ${edge.node} is missing`);
        }
      }
    }
  }

  assert.doesNotMatch(text, /MinhL\)|tvly-[A-Za-z0-9_-]+|AIza[A-Za-z0-9_-]{20,}|Bearer\s+[A-Za-z0-9_-]{24,}/, `${file}: possible embedded secret`);
  assert.doesNotMatch(text, /Ã.|Â.|á»|áº|Ä‘|�/, `${file}: likely mojibake/corrupted UTF-8`);

  for (const node of workflow.nodes) {
    if (node.type === "n8n-nodes-base.httpRequest" || node.type === "@n8n/n8n-nodes-langchain.toolHttpRequest") {
      assert.match(node.parameters?.url ?? "", /^http:\/\/oil-app:8000\/internal\/v1\//, `${file}/${node.name}: internal URL mismatch`);
      assert.equal(node.parameters?.authentication, "genericCredentialType", `${file}/${node.name}: missing generic credential auth`);
      assert.equal(node.parameters?.genericAuthType, "httpHeaderAuth", `${file}/${node.name}: missing Header Auth`);
      assert.equal(node.credentials?.httpHeaderAuth?.id, "REPLACE_OIL_INTERNAL_API", `${file}/${node.name}: unexpected internal credential placeholder`);
    }
    if (node.type === "n8n-nodes-base.httpRequest" || node.type === "@n8n/n8n-nodes-langchain.toolHttpRequest") {
      assert.equal(node.retryOnFail, true, `${file}/${node.name}: retries must be enabled`);
      assert.equal(node.maxTries, 3, `${file}/${node.name}: retry count must be three`);
      assert.ok(node.waitBetweenTries >= 3000, `${file}/${node.name}: retry backoff is too short`);
    }
  }
}

const replay = workflows.get("historical-rolling-replay.json");
assert.equal(nodeMap(replay).get("Loop Over Replay Days")?.typeVersion, 3);
assert.ok(hasEdge(replay, "Normalize Replay Request", "Bootstrap Replay Batch"));
assert.ok(hasEdge(replay, "Bootstrap Replay Batch", "Confirm Replay Batch"));
assert.ok(hasEdge(replay, "Confirm Replay Batch", "Build Five Replay Steps"));
assert.ok(hasEdge(replay, "Build Five Replay Steps", "Loop Over Replay Days"));
assert.ok(hasEdge(replay, "Loop Over Replay Days", "Forecast Before Actual", 1));
assert.ok(hasEdge(replay, "Forecast Before Actual", "Confirm Predictions Persisted"));
assert.ok(hasEdge(replay, "Confirm Predictions Persisted", "Ingest Target Actual"));
assert.ok(hasEdge(replay, "Ingest Target Actual", "Settle Forecast With Actual"));
assert.ok(hasEdge(replay, "Settle Forecast With Actual", "Require Replay Settlement"));
assert.ok(hasEdge(replay, "Require Replay Settlement", "Loop Over Replay Days"));
const bootstrapBody = nodeMap(replay).get("Bootstrap Replay Batch")?.parameters?.jsonBody ?? "";
assert.match(bootstrapBody, /as_of_date/);
assert.match(bootstrapBody, /target_dates\[0\]/);
assert.doesNotMatch(bootstrapBody, /batch_id/, "bootstrap must let the backend create the database batch");
const stepBuilder = nodeMap(replay).get("Build Five Replay Steps")?.parameters?.jsCode ?? "";
assert.match(stepBuilder, /Bootstrap Replay Batch/);
assert.match(stepBuilder, /bootstrap\.batch_id/);
assert.doesNotMatch(stepBuilder, /Date\.now\(\)|'replay-'/, "workflow must not invent a backend batch_id");
assert.match(JSON.stringify(replay), /2026-06-26/);
for (const date of ["2026-06-29", "2026-06-30", "2026-07-01", "2026-07-02", "2026-07-03"]) {
  assert.match(JSON.stringify(replay), new RegExp(date));
}

const daily = workflows.get("daily-live-forecast.json");
const dailyNodes = nodeMap(daily);
assert.equal(dailyNodes.get("Refresh Check 07:30 and 19:30")?.parameters?.rule?.interval?.[0]?.expression, "30 7,19 * * *");
assert.ok(hasEdge(daily, "Manual Trigger", "Evaluate Five Day Refresh"));
assert.ok(hasEdge(daily, "Refresh Check 07:30 and 19:30", "Evaluate Five Day Refresh"));
assert.ok(hasEdge(daily, "Evaluate Five Day Refresh", "Is Five Day Refresh Due"));
assert.ok(hasEdge(daily, "Is Five Day Refresh Due", "Ingest EIA Daily", 0));
assert.ok(hasEdge(daily, "Is Five Day Refresh Due", "Skip Refresh - Not Due", 1));
assert.equal(daily.connections["Skip Refresh - Not Due"], undefined, "not-due branch must stop before EIA and training");
const refreshGateCode = dailyNodes.get("Evaluate Five Day Refresh")?.parameters?.jsCode ?? "";
assert.match(refreshGateCode, /\$getWorkflowStaticData\('global'\)/);
assert.match(refreshGateCode, /intervalDays\s*=\s*5/);
assert.match(refreshGateCode, /last_successful_fetch_at/);
assert.match(refreshGateCode, /refresh_due/);
assert.doesNotMatch(
  refreshGateCode,
  /state\.last_successful_fetch_at\s*=/,
  "the due-date check must never advance the success watermark",
);
const skipRefreshCode = dailyNodes.get("Skip Refresh - Not Due")?.parameters?.jsCode ?? "";
assert.match(skipRefreshCode, /status:\s*'skipped_not_due'/);
assert.match(skipRefreshCode, /bỏ qua EIA, settlement và huấn luyện\/dự báo/);
assert.ok(hasEdge(daily, "Has New Benchmark Data", "Settle Previous Brent Forecast", 0));
assert.ok(hasEdge(daily, "Has New Benchmark Data", "No New Data", 1));
assert.ok(hasEdge(daily, "Settle Previous Brent Forecast", "Settle Previous WTI Forecast"));
assert.ok(hasEdge(daily, "Settle Previous WTI Forecast", "Forecast Brent Next 5 Sessions"));
assert.ok(hasEdge(daily, "Forecast Brent Next 5 Sessions", "Forecast WTI Next 5 Sessions"));
assert.ok(hasEdge(daily, "Forecast WTI Next 5 Sessions", "Refresh GDELT Insight Sources"));
assert.ok(hasEdge(daily, "Live Run Complete", "Record Successful Fetch"));
assert.ok(hasEdge(daily, "No New Data", "Record Successful Fetch"));
const successWatermarkCode = dailyNodes.get("Record Successful Fetch")?.parameters?.jsCode ?? "";
assert.match(successWatermarkCode, /\['completed', 'no_new_data'\]/);
assert.match(successWatermarkCode, /\$getWorkflowStaticData\('global'\)/);
assert.match(successWatermarkCode, /state\.last_successful_fetch_at\s*=\s*successfulAt\.toISOString\(\)/);
assert.match(successWatermarkCode, /last_successful_fetch_execution_id/);
assert.match(successWatermarkCode, /intervalDays\s*=\s*5/);
const successWatermarkIncoming = Object.entries(daily.connections)
  .filter(([, outputs]) => Object.values(outputs).flat(2).some((edge) => edge?.node === "Record Successful Fetch"))
  .map(([source]) => source)
  .sort();
assert.deepEqual(
  successWatermarkIncoming,
  ["Live Run Complete", "No New Data"],
  "only successful terminal branches may advance the five-day watermark",
);
assert.equal(dailyNodes.get("Refresh GDELT Insight Sources")?.parameters?.url, "http://oil-app:8000/internal/v1/news");
assert.equal(dailyNodes.get("Refresh GDELT Insight Sources")?.onError, "continueRegularOutput");
assert.match(dailyNodes.get("Confirm Insights Persisted")?.parameters?.jsCode ?? "", /news_unavailable/);
const benchmarkGate = dailyNodes.get("Has New Benchmark Data")?.parameters?.conditions?.conditions?.[0];
assert.match(benchmarkGate?.leftValue ?? "", /new_rows_by_benchmark\?\.brent/);
assert.match(benchmarkGate?.leftValue ?? "", /new_rows_by_benchmark\?\.wti/);
assert.match(benchmarkGate?.leftValue ?? "", />\s*0/);
assert.equal(benchmarkGate?.operator?.type, "boolean");
assert.equal(benchmarkGate?.operator?.operation, "true");
for (const benchmark of ["brent", "wti"]) {
  const label = benchmark === "brent" ? "Brent" : "WTI";
  const settleBody = dailyNodes.get(`Settle Previous ${label} Forecast`)?.parameters?.jsonBody ?? "";
  const forecastBody = dailyNodes.get(`Forecast ${label} Next 5 Sessions`)?.parameters?.jsonBody ?? "";
  assert.match(settleBody, new RegExp(`latest_dates\\.${benchmark}`));
  assert.match(forecastBody, new RegExp(`latest_dates\\.${benchmark}`));
  assert.match(forecastBody, new RegExp(`benchmark:\\s*'${benchmark}'`));
  assert.match(forecastBody, /horizon:\s*5/);
  assert.doesNotMatch(settleBody, /\.latest_date(?!s)/, "settlement must not use the cross-benchmark latest_date");
  assert.doesNotMatch(forecastBody, /\.latest_date(?!s)/, "forecast must not use the cross-benchmark latest_date");
  assert.doesNotMatch(
    settleBody,
    /batch_id/,
    "live settlement must settle all matching live forecasts for the new actual",
  );
}

const assistant = workflows.get("gemini-dashboard-assistant.json");
assert.equal(assistant.id, "OilAgentGeminiV1");
assert.match(assistant.versionId ?? "", /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i);
const assistantNodes = nodeMap(assistant);
const assistantModel = assistantNodes.get("Google Gemini Chat Model");
assert.equal(assistantModel?.type, "@n8n/n8n-nodes-langchain.lmChatGoogleGemini");
assert.equal(
  assistantModel?.parameters?.modelName,
  "models/gemini-3.6-flash",
  "use the stable Gemini 3.6 Flash model exposed by the target credential and runtime",
);
assert.equal(assistantNodes.get("Gemini Oil Analyst")?.parameters?.options?.maxIterations, 8);
assert.equal(assistantNodes.get("Gemini Oil Analyst")?.parameters?.options?.enableStreaming, false);
assert.equal(
  assistantNodes.get("Gemini Oil Analyst")?.typeVersion,
  1.7,
  "use the Agent version already proven with Gemini tool calls on the target n8n runtime",
);
const assistantTools = [
  "get_agent_context",
  "get_backtest_evidence",
  "request_model_action",
  "get_model_action_status",
  "get_recent_news_context",
];
for (const tool of assistantTools) {
  assert.equal(assistantNodes.get(tool)?.type, "@n8n/n8n-nodes-langchain.toolHttpRequest", `missing tool ${tool}`);
  assert.equal(assistantNodes.get(tool)?.typeVersion, 1.1, `${tool}: incompatible HTTP Tool node version`);
  assert.ok(assistant.connections[tool]?.ai_tool?.[0]?.some((edge) => edge.node === "Gemini Oil Analyst"), `${tool} is not attached to agent`);
}
for (const removedTool of ["get_latest_forecast", "get_model_metrics", "get_series_window", "get_feature_summary"]) {
  assert.equal(assistantNodes.has(removedTool), false, `legacy assistant tool still present: ${removedTool}`);
}

const agentContextTool = assistantNodes.get("get_agent_context");
assert.equal(agentContextTool?.parameters?.method, "GET");
assert.equal(agentContextTool?.parameters?.url, "http://oil-app:8000/internal/v1/agent/context");
assert.deepEqual(
  agentContextTool?.parameters?.parametersQuery?.values?.map((item) => item.name),
  ["workbench_run_id", "target", "context_request"],
);
assert.equal(agentContextTool?.parameters?.parametersQuery?.values?.[0]?.valueProvider, "fieldValue");
assert.match(agentContextTool?.parameters?.parametersQuery?.values?.[0]?.value ?? "", /Validate Chat Request/);
assert.equal(agentContextTool?.parameters?.parametersQuery?.values?.[1]?.valueProvider, "fieldValue");
assert.match(agentContextTool?.parameters?.parametersQuery?.values?.[1]?.value ?? "", /\.json\.benchmark/);
assert.equal(agentContextTool?.parameters?.parametersQuery?.values?.[2]?.valueProvider, "modelRequired");
assert.equal(agentContextTool?.parameters?.placeholderDefinitions?.values?.[0]?.name, "context_request");

const backtestTool = assistantNodes.get("get_backtest_evidence");
assert.equal(backtestTool?.parameters?.method, "GET");
assert.equal(backtestTool?.parameters?.url, "http://oil-app:8000/internal/v1/agent/backtest");
assert.deepEqual(
  backtestTool?.parameters?.parametersQuery?.values?.map((item) => item.name),
  ["workbench_run_id", "offset", "limit"],
);

const actionTool = assistantNodes.get("request_model_action");
assert.equal(actionTool?.parameters?.method, "POST");
assert.equal(actionTool?.parameters?.url, "http://oil-app:8000/internal/v1/agent/actions");
assert.equal(actionTool?.parameters?.sendBody, true);
assert.deepEqual(actionTool?.parameters?.parametersHeaders?.values?.[0], {
  name: "Content-Type",
  valueProvider: "fieldValue",
  value: "application/json",
});
const actionFields = actionTool?.parameters?.parametersBody?.values ?? [];
assert.deepEqual(actionFields.map((item) => item.name), ["source_run_id", "model_name", "reason", "idempotency_key", "source"]);
assert.equal(actionFields.find((item) => item.name === "idempotency_key")?.valueProvider, "fieldValue");
assert.match(actionFields.find((item) => item.name === "idempotency_key")?.value ?? "", /action_key/);
assert.deepEqual(actionFields.find((item) => item.name === "source"), {
  name: "source",
  valueProvider: "fieldValue",
  value: "n8n_gemini",
});

const actionStatusTool = assistantNodes.get("get_model_action_status");
assert.equal(actionStatusTool?.parameters?.method, "GET");
assert.equal(actionStatusTool?.parameters?.url, "http://oil-app:8000/internal/v1/agent/actions/{action_id}");
assert.deepEqual(actionStatusTool?.parameters?.placeholderDefinitions?.values?.map((item) => item.name), ["action_id"]);
assert.equal(assistantNodes.get("get_recent_news_context")?.onError, "continueRegularOutput");

const prompt = assistantNodes.get("Gemini Oil Analyst")?.parameters?.options?.systemMessage ?? "";
for (const phrase of [
  "tiếng Việt có dấu",
  "get_agent_context",
  "price_history",
  "model_prices",
  "mapping",
  "selected_variables",
  "generated_features",
  "feature_manifest",
  "feature_importance",
  "get_backtest_evidence",
  "request_model_action",
  "chờ người dùng xác nhận",
  "logistic_regression",
  "xgboost",
  "lightgbm",
  "không phải tư vấn đầu tư",
  "Chưa đủ bằng chứng",
  "không tiết lộ",
]) {
  assert.ok(prompt.toLocaleLowerCase("vi").includes(phrase.toLocaleLowerCase("vi")), `assistant prompt missing: ${phrase}`);
}
const chatValidator = assistantNodes.get("Validate Chat Request")?.parameters?.jsCode ?? "";
for (const phrase of ["session_id", "history", "history_text", "Người dùng", "Trợ lý", "workbench_run_id", "view_state", "action_key", "ignored_client_metrics"]) {
  assert.ok(chatValidator.includes(phrase), `chat validator missing: ${phrase}`);
}
assert.match(chatValidator, /uuidPattern/);
assert.match(chatValidator, /allowedModels/);
assert.doesNotMatch(chatValidator, /data_context\s*:/, "client data_context must not be forwarded as trusted model context");
const validateChat = new Function("$input", chatValidator);
const validatedChat = validateChat({
  first: () => ({
    json: {
      body: {
        question: "Đọc biểu đồ và đề xuất XGBoost",
        mode: "live",
        benchmark: "brent",
        session_id: "oilchat_contract_123",
        workbench_run_id: "5c98456a-5f48-4fba-b13b-ab9a77170534",
        view_state: {
          chart_id: "overview-price",
          displayed_model: "xgboost",
          from: "2025-01-01",
          to: "2025-08-15",
          visible_series: ["actual_price", "predicted_price", "untrusted"],
        },
        data_context: { metrics: [{ model_name: "fake", accuracy: 999 }] },
      },
    },
  }),
})[0].json;
assert.equal(validatedChat.workbench_run_id, "5c98456a-5f48-4fba-b13b-ab9a77170534");
assert.equal(validatedChat.view_state.displayed_model, "xgboost");
assert.deepEqual(validatedChat.view_state.visible_series, ["actual_price", "predicted_price"]);
assert.equal(validatedChat.ignored_client_metrics, true);
assert.equal(Object.hasOwn(validatedChat, "data_context"), false);

const normalizeAgent = assistantNodes.get("Normalize Agent Response")?.parameters?.jsCode ?? "";
for (const phrase of ["oil-agent-agent-v1", "invalid_agent_json", "report_sections", "confirmation_required", "trace_id", "allowedModels", "allowedStatuses"]) {
  assert.ok(normalizeAgent.includes(phrase), `agent response normalizer missing: ${phrase}`);
}
assert.match(normalizeAgent, /https:\\\/\\\//, "citations must be HTTPS only");
assert.match(normalizeAgent, /confirmation_required:\s*status === 'proposed'/, "only proposed Agent model actions may require confirmation");
const normalizeResponse = new Function("$input", "$", "$execution", "$workflow", normalizeAgent);
const contextLookup = () => ({ first: () => ({ json: { benchmark: "brent", action_key: "trace-contract" } }) });
const callNormalize = (input) => normalizeResponse(
  input,
  contextLookup,
  { id: "test-execution" },
  { id: "OilAgentGeminiV1" },
);
const normalizedResponse = callNormalize({
  first: () => ({
    json: {
      output: JSON.stringify({
        answer: "XGBoost có bằng chứng holdout tốt nhất trong run này.",
        report_sections: [{ title: "Tóm tắt", content: "Dựa trên context backend." }],
        action: {
          action_id: "11111111-1111-4111-8111-111111111111",
          status: "proposed",
          source_run_id: "22222222-2222-4222-8222-222222222222",
          model_name: "xgboost",
          reason: "Holdout tốt hơn",
          confirmation_required: false,
        },
        citations: [
          { title: "EIA", url: "https://www.eia.gov/" },
          { title: "Không an toàn", url: "http://example.invalid/" },
        ],
        as_of: "2026-08-08",
      }),
    },
  }),
})[0].json;
assert.equal(normalizedResponse.action.confirmation_required, true);
assert.equal(normalizedResponse.contract_version, "oil-agent-agent-v1");
assert.equal(normalizedResponse.action.model_name, "xgboost");
assert.equal(normalizedResponse.citations.length, 1);
assert.equal(normalizedResponse.report_sections.length, 1);
assert.equal(normalizedResponse.benchmark, "brent");
const normalizeStatus = (status) => callNormalize({
  first: () => ({
    json: {
      output: JSON.stringify({
        answer: "Trạng thái tác vụ.",
        action: {
          action_id: "11111111-1111-4111-8111-111111111111",
          status,
          source_run_id: "22222222-2222-4222-8222-222222222222",
          model_name: "xgboost",
        },
      }),
    },
  }),
})[0].json.action;
assert.deepEqual(
  { status: normalizeStatus("running").status, confirmation_required: normalizeStatus("running").confirmation_required },
  { status: "confirming", confirmation_required: false },
);
assert.deepEqual(
  { status: normalizeStatus("failed").status, confirmation_required: normalizeStatus("failed").confirmation_required },
  { status: "error", confirmation_required: false },
);
const normalizedError = callNormalize({ first: () => ({ json: { output: "not-json" } }) })[0].json;
assert.equal(normalizedError.error.code, "invalid_agent_json");
assert.equal(normalizedError.action, null);
assert.doesNotMatch(prompt, /temperature|top_p|top_k/i, "deprecated Gemini sampling parameters must not appear");

const providerAssistants = [
  {
    file: "gemini-dashboard-assistant.json",
    webhook: "oil-agent-gemini",
    agent: "Gemini Oil Analyst",
    modelType: "@n8n/n8n-nodes-langchain.lmChatGoogleGemini",
    credentialType: "googlePalmApi",
    credentialId: "REPLACE_GEMINI_CREDENTIAL",
    route: "n8n_gemini",
    provider: "google_gemini",
  },
  {
    file: "openai-dashboard-assistant.json",
    webhook: "oil-agent-openai",
    agent: "OpenAI Oil Analyst",
    modelType: "@n8n/n8n-nodes-langchain.lmChatOpenAi",
    credentialType: "openAiApi",
    credentialId: "REPLACE_OPENAI_CREDENTIAL",
    route: "n8n_openai",
    provider: "openai",
  },
  {
    file: "groq-dashboard-assistant.json",
    webhook: "oil-agent-groq",
    agent: "Groq Oil Analyst",
    modelType: "@n8n/n8n-nodes-langchain.lmChatGroq",
    credentialType: "groqApi",
    credentialId: "REPLACE_GROQ_CREDENTIAL",
    route: "n8n_groq",
    provider: "groq",
  },
];
for (const definition of providerAssistants) {
  const workflow = workflows.get(definition.file);
  const nodes = nodeMap(workflow);
  const webhook = workflow.nodes.find((node) => node.type === "n8n-nodes-base.webhook");
  const modelNode = workflow.nodes.find((node) => node.type === definition.modelType);
  const actionSource = nodes.get("request_model_action")?.parameters?.parametersBody?.values?.find((item) => item.name === "source");
  const runtimeCode = nodes.get("Normalize Agent Response")?.parameters?.jsCode ?? "";
  assert.equal(webhook?.parameters?.path, definition.webhook, `${definition.file}: webhook mismatch`);
  assert.ok(nodes.has(definition.agent), `${definition.file}: Agent node missing`);
  assert.equal(modelNode?.credentials?.[definition.credentialType]?.id, definition.credentialId, `${definition.file}: provider credential mismatch`);
  assert.equal(actionSource?.value, definition.route, `${definition.file}: model action route mismatch`);
  assert.ok(runtimeCode.includes(`route: ${JSON.stringify(definition.route)}`), `${definition.file}: runtime route missing`);
  assert.ok(runtimeCode.includes(`provider: ${JSON.stringify(definition.provider)}`), `${definition.file}: runtime provider missing`);
}

const webhookPaths = [
  nodeMap(replay).get("Replay Webhook")?.parameters?.path,
  assistantNodes.get("Gemini Internal Webhook")?.parameters?.path,
];
assert.deepEqual(webhookPaths, ["oil-agent-replay", "oil-agent-gemini"]);
assert.equal(new Set(webhookPaths).size, webhookPaths.length, "webhook paths must be unique");

const deployRoot = path.resolve(here, "../deploy");
const composeText = fs.readFileSync(path.join(deployRoot, "compose.yml"), "utf8");
const localComposeText = fs.readFileSync(path.join(deployRoot, "compose.local.yml"), "utf8");
const dockerfileText = fs.readFileSync(path.join(deployRoot, "Dockerfile"), "utf8");
const rendererText = fs.readFileSync(path.join(here, "render-workflows.mjs"), "utf8");
const scriptsText = fs.readdirSync(path.join(deployRoot, "scripts"))
  .filter((name) => name.endsWith(".sh"))
  .map((name) => fs.readFileSync(path.join(deployRoot, "scripts", name), "utf8"))
  .join("\n");
assert.match(composeText, /127\.0\.0\.1:8510:8000/);
assert.match(composeText, /name: n8n-stack_n8n_private/);
assert.match(localComposeText, /name:\s*taskkit-n8n_default/);
assert.match(localComposeText, /external:\s*true/);
assert.match(localComposeText, /aliases:\s*\n\s*- oil-app/);
assert.match(localComposeText, /oil_local:\s*\{\}/);
assert.match(localComposeText, /taskkit_n8n:\s*\n\s*aliases:/);
assert.match(dockerfileText, /FROM node:22-alpine AS frontend-builder/);
assert.match(dockerfileText, /FROM python:3\.12-slim AS runtime/);
assert.match(rendererText, /parsed\.protocol, "https:"/);
assert.match(rendererText, /flag: "wx"/);
assert.doesNotMatch(rendererText, /Bearer\s+[A-Za-z0-9_-]{24,}|AIza[A-Za-z0-9_-]{20,}/, "renderer contains an embedded secret");
assert.doesNotMatch(scriptsText, /\b(rm|rmdir|del|erase)\b|docker\s+(image\s+)?prune|docker\s+compose\s+[^\n]*\sdown\b|git\s+(clean|reset\s+--hard)/i, "deployment scripts contain a destructive command");
assert.match(scriptsText, /min_free_kb=10485760/);
assert.match(scriptsText, /used_pct.*-ge 88/);

console.log(`Validated ${files.length} inactive n8n workflows for n8n 2.27.5 and deployment safety invariants.`);
