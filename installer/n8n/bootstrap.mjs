import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const runtimeDirectory = process.env.OIL_INSTALLER_RUNTIME_DIR?.trim() || "/run/oil-installer";
const workflowDirectory = process.env.OIL_WORKFLOW_DIR?.trim() || "/opt/oil-workflows";

function requireEnvironment(name) {
  const value = process.env[name]?.trim();
  if (!value) {
    throw new Error(`Missing required environment variable: ${name}`);
  }
  return value;
}

function runN8n(args, options = {}) {
  const { allowNoCredentials = false, ...spawnOptions } = options;
  const result = spawnSync("n8n", args, {
    encoding: "utf8",
    env: process.env,
    ...spawnOptions,
  });
  if (result.status !== 0) {
    const detail = [result.stdout, result.stderr].filter(Boolean).join("\n").trim();
    if (allowNoCredentials && /No credentials found with specified filters/u.test(detail)) {
      return result.stdout ?? "";
    }
    throw new Error(`n8n ${args.join(" ")} failed${detail ? `: ${detail}` : ""}`);
  }
  return result.stdout ?? "";
}

function listWorkflows(activeOnly = false) {
  const args = ["list:workflow"];
  if (activeOnly) args.push("--active=true");
  const output = runN8n(args);
  const workflows = new Map();
  for (const rawLine of output.split(/\r?\n/u)) {
    const separator = rawLine.indexOf("|");
    if (separator <= 0) continue;
    const id = rawLine.slice(0, separator).trim();
    const name = rawLine.slice(separator + 1).trim();
    if (id && name) workflows.set(name, id);
  }
  return workflows;
}

function listCredentialIds() {
  const outputPath = path.join(runtimeDirectory, "existing-credentials.json");
  runN8n(["export:credentials", "--all", "--output", outputPath], { allowNoCredentials: true });
  if (!fs.existsSync(outputPath)) return new Set();
  const parsed = JSON.parse(fs.readFileSync(outputPath, "utf8"));
  return new Set((Array.isArray(parsed) ? parsed : [parsed]).map((item) => item?.id).filter(Boolean));
}

fs.mkdirSync(runtimeDirectory, { recursive: true, mode: 0o700 });

const internalToken = requireEnvironment("OIL_INTERNAL_API_TOKEN");
const webhookToken = requireEnvironment("OIL_N8N_WEBHOOK_TOKEN");
const geminiApiKey = process.env.OIL_GEMINI_BOOTSTRAP_API_KEY?.trim() || "PENDING_UI_CONFIGURATION";
const openAiApiKey = process.env.OIL_OPENAI_BOOTSTRAP_API_KEY?.trim() || "PENDING_UI_CONFIGURATION";
const groqApiKey = process.env.OIL_GROQ_BOOTSTRAP_API_KEY?.trim() || "PENDING_UI_CONFIGURATION";

const credentialDefinitions = [
  {
    id: "REPLACE_OIL_INTERNAL_API",
    name: "Oil Agent Internal API",
    type: "httpHeaderAuth",
    data: { name: "Authorization", value: `Bearer ${internalToken}` },
  },
  {
    id: "REPLACE_OIL_WEBHOOK_AUTH",
    name: "Oil Agent Webhook Auth",
    type: "httpHeaderAuth",
    data: { name: "Authorization", value: `Bearer ${webhookToken}` },
  },
  {
    id: "REPLACE_GEMINI_CREDENTIAL",
    name: "Oil Agent Google Gemini API",
    type: "googlePalmApi",
    data: {
      host: "https://generativelanguage.googleapis.com",
      apiKey: geminiApiKey,
    },
  },
  {
    id: "REPLACE_OPENAI_CREDENTIAL",
    name: "Oil Agent OpenAI API",
    type: "openAiApi",
    data: { apiKey: openAiApiKey },
  },
  {
    id: "REPLACE_GROQ_CREDENTIAL",
    name: "Oil Agent Groq API",
    type: "groqApi",
    data: { apiKey: groqApiKey },
  },
];

// The two internal tokens are derived from the environment file, so they are
// re-imported on every run: if the installer regenerated them, the copy held by
// n8n would otherwise keep the previous value and every internal call would
// answer 401.  Provider API keys are the opposite case - the user enters those
// through the UI, so they are only created when absent and never overwritten.
const ALWAYS_SYNCED_CREDENTIALS = new Set(["REPLACE_OIL_INTERNAL_API", "REPLACE_OIL_WEBHOOK_AUTH"]);

const existingCredentialIds = listCredentialIds();
const credentialsToImport = credentialDefinitions.filter(
  ({ id }) => ALWAYS_SYNCED_CREDENTIALS.has(id) || !existingCredentialIds.has(id),
);
if (credentialsToImport.length > 0) {
  const credentialPath = path.join(runtimeDirectory, "credentials.json");
  fs.writeFileSync(credentialPath, JSON.stringify(credentialsToImport), { encoding: "utf8", mode: 0o600 });
  runN8n([
    "import:credentials",
    "--input",
    credentialPath,
    "--include",
    "id,name,type,data",
  ]);
}

const workflowDefinitions = [
  {
    file: "historical-rolling-replay.json",
    name: "Oil Agent | Historical Rolling Replay",
    id: "OilAgentReplayV1",
  },
  {
    file: "daily-live-forecast.json",
    name: "Oil Agent | Daily Live Forecast",
    id: "OilAgentDailyV1",
  },
  {
    file: "gemini-dashboard-assistant.json",
    name: "Oil Agent | Gemini Dashboard Assistant",
    id: "OilAgentGeminiV1",
  },
  {
    file: "openai-dashboard-assistant.json",
    name: "Oil Agent | OpenAI Dashboard Assistant",
    id: "OilAgentOpenAIV1",
  },
  {
    file: "groq-dashboard-assistant.json",
    name: "Oil Agent | Groq Dashboard Assistant",
    id: "OilAgentGroqV1",
  },
];

let workflows = listWorkflows();
for (const definition of workflowDefinitions) {
  const workflowPath = path.join(workflowDirectory, definition.file);
  if (!fs.existsSync(workflowPath)) {
    throw new Error(`Workflow source not found: ${workflowPath}`);
  }
  const renderedWorkflow = JSON.parse(fs.readFileSync(workflowPath, "utf8"));
  // Import by the existing id when upgrading in place. This updates the
  // workflow definition without creating a duplicate, then publish below.
  renderedWorkflow.id = workflows.get(definition.name) ?? definition.id;
  renderedWorkflow.active = false;
  const renderedPath = path.join(runtimeDirectory, `workflow-${definition.id}.json`);
  fs.writeFileSync(renderedPath, JSON.stringify(renderedWorkflow), { encoding: "utf8", mode: 0o600 });
  runN8n(["import:workflow", "--input", renderedPath]);
  workflows = listWorkflows();
  if (!workflows.has(definition.name)) {
    throw new Error(`Workflow was imported but cannot be found by name: ${definition.name}`);
  }
}

for (const definition of workflowDefinitions) {
  const id = workflows.get(definition.name);
  if (!id) throw new Error(`Missing imported workflow: ${definition.name}`);
  runN8n(["publish:workflow", "--id", id]);
}

const activeWorkflows = listWorkflows(true);
const missingActive = workflowDefinitions.filter(({ name }) => !activeWorkflows.has(name));
if (missingActive.length > 0) {
  throw new Error(`Workflows were not published: ${missingActive.map(({ name }) => name).join(", ")}`);
}

console.log(
  JSON.stringify({
    status: "ok",
    credentialsImported: credentialsToImport.map(({ id }) => id),
    workflows: workflowDefinitions.map(({ name }) => ({ name, id: activeWorkflows.get(name), active: true })),
  }),
);
