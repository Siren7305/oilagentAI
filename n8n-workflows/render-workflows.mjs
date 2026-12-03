import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const files = [
  "historical-rolling-replay.json",
  "daily-live-forecast.json",
  "gemini-dashboard-assistant.json",
];

function readOption(name) {
  const index = process.argv.indexOf(name);
  return index >= 0 ? process.argv[index + 1] : undefined;
}

const rawBaseUrl = readOption("--base-url");
const rawOutput = readOption("--out");
if (!rawBaseUrl || !rawOutput) {
  throw new Error("Usage: node render-workflows.mjs --base-url https://BACKEND_HOST --out PATH_TO_EMPTY_OUTPUT_DIRECTORY");
}

const parsed = new URL(rawBaseUrl);
assert.equal(parsed.protocol, "https:", "The remote backend base URL must use HTTPS");
assert.equal(parsed.username, "", "Do not embed credentials in the backend URL");
assert.equal(parsed.password, "", "Do not embed credentials in the backend URL");
assert.equal(parsed.search, "", "The backend base URL must not contain a query string");
assert.equal(parsed.hash, "", "The backend base URL must not contain a fragment");
const baseUrl = parsed.href.replace(/\/$/, "");
const dockerInternalBaseUrl = "http://oil-app:8000";

const outputDirectory = path.resolve(rawOutput);
fs.mkdirSync(outputDirectory, { recursive: true });

for (const file of files) {
  const destination = path.join(outputDirectory, file);
  assert.equal(fs.existsSync(destination), false, `Refusing to overwrite existing rendered workflow: ${destination}`);

  const workflow = JSON.parse(fs.readFileSync(path.join(here, file), "utf8"));
  assert.equal(workflow.active, false, `${file}: source workflow must be inactive`);
  const internalUrlNodes = workflow.nodes.filter((node) => (
    typeof node.parameters?.url === "string"
    && node.parameters.url.startsWith(`${dockerInternalBaseUrl}/internal/v1/`)
  ));
  let replacements = 0;
  for (const node of workflow.nodes) {
    const url = node.parameters?.url;
    if (typeof url === "string" && url.startsWith(`${dockerInternalBaseUrl}/internal/v1/`)) {
      node.parameters.url = `${baseUrl}${url.slice(dockerInternalBaseUrl.length)}`;
      replacements += 1;
    }
  }
  assert.ok(replacements > 0, `${file}: no backend URLs were rendered`);
  assert.equal(replacements, internalUrlNodes.length, `${file}: not every internal backend URL was rendered`);
  assert.doesNotMatch(JSON.stringify(workflow), /http:\/\/oil-app:8000\/internal\/v1\//, `${file}: Docker URL leaked into rendered copy`);
  assert.equal(workflow.active, false, `${file}: rendered workflow must remain inactive`);
  fs.writeFileSync(destination, `${JSON.stringify(workflow, null, 2)}\n`, { encoding: "utf8", flag: "wx" });
  console.log(`${file}: rendered ${replacements} backend URL(s)`);
}

console.log(`Rendered ${files.length} inactive workflows to ${outputDirectory}. Credentials and secrets were not added.`);
