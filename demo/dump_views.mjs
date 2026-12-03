/* Công cụ soát nhanh: in ra nội dung thật sự hiển thị của từng màn hình. */

import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const require = createRequire(join(HERE, "..", "frontend", "package.json"));
const { JSDOM, VirtualConsole } = require("jsdom");

const page = readFileSync(join(HERE, "oil-agent-demo.html"), "utf8");
const virtualConsole = new VirtualConsole();
const errors = [];
virtualConsole.on("jsdomError", (error) => errors.push(error.message));
virtualConsole.on("error", (...args) => errors.push(args.join(" ")));

const dom = new JSDOM(`<!doctype html><html lang="vi"><head><meta charset="utf-8"></head><body>${page}</body></html>`, {
  runScripts: "dangerously",
  pretendToBeVisual: true,
  url: "https://demo.local/",
  virtualConsole,
  beforeParse(window) {
    window.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
    window.fetch = globalThis.fetch;
    window.Response = globalThis.Response;
    window.Headers = globalThis.Headers;
    window.Request = globalThis.Request;
  },
});

const { window } = dom;
const doc = window.document;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const text = () => (doc.getElementById("root")?.textContent ?? "").replace(/\s+/g, " ");

await sleep(3000);
const wanted = process.argv[2];
const buttons = [...doc.querySelectorAll(".sidebar-nav .nav-item")];
for (const button of buttons) {
  const label = button.textContent.trim();
  if (wanted && label !== wanted) continue;
  button.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  await sleep(1000);
  console.log(`\n===== ${label} =====\n${text().slice(0, 2500)}`);
}

if (process.argv.includes("--chat")) {
  const assistant = buttons.find((item) => item.textContent.includes("AI Agent"));
  assistant.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  await sleep(800);
  const suggestion = [...doc.querySelectorAll("button")].find((item) => item.textContent.trim() === "So sánh kết quả 3 mô hình");
  console.log("\nnút gợi ý:", suggestion ? suggestion.outerHTML.slice(0, 200) : "KHÔNG THẤY");
  suggestion?.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  for (const wait of [1500, 3000, 6000]) {
    await sleep(wait === 1500 ? 1500 : 3000);
    console.log(`\n--- sau ${wait}ms ---\n${text().slice(0, 3000)}`);
  }
}

console.log("\nlỗi:", errors.slice(0, 5));
dom.window.close();
