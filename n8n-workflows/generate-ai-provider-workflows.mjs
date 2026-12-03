import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const directory = path.dirname(fileURLToPath(import.meta.url));
const sourcePath = path.join(directory, "gemini-dashboard-assistant.json");
const source = JSON.parse(fs.readFileSync(sourcePath, "utf8"));
const splitPrecisionRule = "13. Với chia 80/20, train_rows mới là số dòng thực tế được fit; train_partition_rows gồm cả purged_rows và không được gọi là số dòng train. Khi báo cáo phải nêu train_rows, purged_rows và test_rows nếu các trường này tồn tại.";

const providers = [
  {
    file: "gemini-dashboard-assistant.json",
    id: "OilAgentGeminiV1",
    workflowName: "Oil Agent | Gemini Dashboard Assistant",
    label: "Google Gemini",
    nodeLabel: "Gemini",
    provider: "google_gemini",
    route: "n8n_gemini",
    webhookPath: "oil-agent-gemini",
    model: "models/gemini-3.6-flash",
    modelNode: {
      name: "Google Gemini Chat Model",
      type: "@n8n/n8n-nodes-langchain.lmChatGoogleGemini",
      typeVersion: 1,
      parameters: { modelName: "models/gemini-3.6-flash", options: { temperature: 0.1 } },
      credentials: { googlePalmApi: { id: "REPLACE_GEMINI_CREDENTIAL", name: "Oil Agent Google Gemini API" } },
    },
  },
  {
    file: "openai-dashboard-assistant.json",
    id: "OilAgentOpenAIV1",
    workflowName: "Oil Agent | OpenAI Dashboard Assistant",
    label: "OpenAI",
    nodeLabel: "OpenAI",
    provider: "openai",
    route: "n8n_openai",
    webhookPath: "oil-agent-openai",
    model: "gpt-4.1-mini",
    modelNode: {
      name: "OpenAI Chat Model",
      type: "@n8n/n8n-nodes-langchain.lmChatOpenAi",
      typeVersion: 1.3,
      parameters: {
        model: { __rl: true, value: "gpt-4.1-mini", mode: "list", cachedResultName: "gpt-4.1-mini" },
        builtInTools: {},
        options: { temperature: 0.1 },
      },
      credentials: { openAiApi: { id: "REPLACE_OPENAI_CREDENTIAL", name: "Oil Agent OpenAI API" } },
    },
  },
  {
    file: "groq-dashboard-assistant.json",
    id: "OilAgentGroqV1",
    workflowName: "Oil Agent | Groq Dashboard Assistant",
    label: "Groq",
    nodeLabel: "Groq",
    provider: "groq",
    route: "n8n_groq",
    webhookPath: "oil-agent-groq",
    model: "openai/gpt-oss-120b",
    modelNode: {
      name: "Groq Chat Model",
      type: "@n8n/n8n-nodes-langchain.lmChatGroq",
      typeVersion: 1,
      parameters: { model: "openai/gpt-oss-120b", options: { temperature: 0.1, maxTokensToSample: 700 } },
      credentials: { groqApi: { id: "REPLACE_GROQ_CREDENTIAL", name: "Oil Agent Groq API" } },
    },
  },
];

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function providerText(value, label) {
  return String(value ?? "")
    .replace(/Google Gemini|OpenAI|Groq/gu, "__AI_PROVIDER__")
    .replace(/Gemini/gu, "__AI_PROVIDER__")
    .replace(/__AI_PROVIDER__/gu, label);
}

function renameConnectionNodes(value, names) {
  if (Array.isArray(value)) return value.map((item) => renameConnectionNodes(item, names));
  if (!value || typeof value !== "object") return value;
  const output = {};
  for (const [key, child] of Object.entries(value)) {
    output[key] = key === "node" && typeof child === "string"
      ? (names.get(child) ?? child)
      : renameConnectionNodes(child, names);
  }
  return output;
}

function buildWorkflow(definition) {
  const workflow = clone(source);
  const webhook = workflow.nodes.find((node) => node.type === "n8n-nodes-base.webhook");
  const agent = workflow.nodes.find((node) => node.type === "@n8n/n8n-nodes-langchain.agent");
  const model = workflow.nodes.find((node) => node.type.startsWith("@n8n/n8n-nodes-langchain.lmChat"));
  const normalizer = workflow.nodes.find((node) => node.name === "Normalize Agent Response");
  const actionTool = workflow.nodes.find((node) => node.name === "request_model_action");
  if (!webhook || !agent || !model || !normalizer || !actionTool) throw new Error("Canonical assistant workflow is missing required nodes.");

  const names = new Map([
    [webhook.name, `${definition.nodeLabel} Internal Webhook`],
    [agent.name, `${definition.nodeLabel} Oil Analyst`],
    [model.name, definition.modelNode.name],
  ]);

  workflow.id = definition.id;
  workflow.name = definition.workflowName;
  workflow.active = false;
  webhook.name = names.get(webhook.name);
  webhook.parameters.path = definition.webhookPath;
  agent.name = names.get(agent.name);
  agent.parameters.options = agent.parameters.options ?? {};
  const providerSystemMessage = providerText(agent.parameters.options.systemMessage, definition.label);
  agent.parameters.options.systemMessage = providerSystemMessage.includes(splitPrecisionRule)
    ? providerSystemMessage
    : `${providerSystemMessage}\n\n${splitPrecisionRule}`;

  model.name = definition.modelNode.name;
  model.type = definition.modelNode.type;
  model.typeVersion = definition.modelNode.typeVersion;
  model.parameters = clone(definition.modelNode.parameters);
  model.credentials = clone(definition.modelNode.credentials);

  const actionSource = actionTool.parameters?.parametersBody?.values?.find((item) => item.name === "source");
  if (!actionSource) throw new Error("Canonical assistant workflow is missing the model-action source field.");
  actionSource.value = definition.route;

  let normalizeCode = providerText(normalizer.parameters.jsCode, definition.label);
  normalizeCode = normalizeCode.replace(/\n\s*runtime:\s*\{[^\n]*\},/gu, "");
  const runtimeLine = `  runtime: { route: ${JSON.stringify(definition.route)}, provider: ${JSON.stringify(definition.provider)}, model: ${JSON.stringify(definition.model)}, execution_id: String($execution?.id ?? ''), workflow_id: String($workflow?.id ?? '') },\n`;
  normalizeCode = normalizeCode.replace(
    "  trace_id: context.action_key, error,\n",
    `  trace_id: context.action_key, error,\n${runtimeLine}`,
  );
  normalizer.parameters.jsCode = normalizeCode;

  const renamedConnections = {};
  for (const [nodeName, connection] of Object.entries(workflow.connections ?? {})) {
    renamedConnections[names.get(nodeName) ?? nodeName] = renameConnectionNodes(connection, names);
  }
  workflow.connections = renamedConnections;
  return workflow;
}

for (const definition of providers) {
  const output = buildWorkflow(definition);
  fs.writeFileSync(path.join(directory, definition.file), `${JSON.stringify(output, null, 2)}\n`, "utf8");
}

console.log(JSON.stringify({ status: "ok", files: providers.map(({ file }) => file) }));
