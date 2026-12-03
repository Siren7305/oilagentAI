/*
 * Kiểm tra trang demo bằng jsdom: nạp đúng tệp HTML sẽ xuất bản, chạy toàn bộ
 * mã ứng dụng, rồi bấm qua từng mục điều hướng và đối chiếu nội dung hiển thị.
 * Biểu đồ ECharts không vẽ trong jsdom (ứng dụng tự bỏ qua khi khung rộng 0px),
 * phần còn lại của giao diện đều được dựng thật.
 */

import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const require = createRequire(join(HERE, "..", "frontend", "package.json"));
const { JSDOM, VirtualConsole } = require("jsdom");

const page = readFileSync(join(HERE, "oil-agent-demo.html"), "utf8");
// Các mốc kiểm tra lấy từ chính dữ liệu đã sinh, không viết cứng, để đổi bộ dữ
// liệu đầu vào là kịch bản kiểm tra vẫn đúng.
const demo = JSON.parse(readFileSync(join(HERE, "demo-data.json"), "utf8"));
const datasetName = demo.workbench.preview.filename;
const datasetRows = demo.workbench.preview.row_count;
const latestActual = demo.dashboard.live.kpis.latest_actual;
const priceNeedle = new RegExp(String.raw`${Math.trunc(latestActual)}[,.]\d`);
const rowsNeedle = new RegExp(
  [String(datasetRows), datasetRows.toLocaleString("vi-VN"), datasetRows.toLocaleString("en-US")]
    .map((value) => value.replace(/[.,]/g, "[.,]"))
    .join("|"),
);
// Bọc giống cách trang Artifact bọc nội dung khi xuất bản.
const document_ = `<!doctype html>\n<html lang="vi">\n<head>\n<meta charset="utf-8" />\n</head>\n<body>\n${page}\n</body>\n</html>`;

// Chế độ phụ: giả lập canvas để ECharts thật sự khởi tạo và vẽ với dữ liệu demo.
const CHART_MODE = process.env.DEMO_VERIFY_CHART === "1";

function installCanvasStubs(window) {
  Object.defineProperty(window.navigator, "userAgent", {
    value: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    configurable: true,
  });
  const size = { width: 960, height: 420 };
  Object.defineProperty(window.HTMLElement.prototype, "clientWidth", { get: () => size.width, configurable: true });
  Object.defineProperty(window.HTMLElement.prototype, "clientHeight", { get: () => size.height, configurable: true });
  window.Element.prototype.getBoundingClientRect = function () {
    return { x: 0, y: 0, top: 0, left: 0, right: size.width, bottom: size.height, ...size, toJSON() {} };
  };
  window.HTMLCanvasElement.prototype.getContext = function () {
    return new Proxy({}, {
      get(target, property) {
        if (property === "measureText") {
          return (value) => ({ width: String(value).length * 7, actualBoundingBoxAscent: 8, actualBoundingBoxDescent: 2 });
        }
        if (property === "createLinearGradient" || property === "createRadialGradient") {
          return () => ({ addColorStop() {} });
        }
        if (property === "getImageData") return () => ({ data: new Uint8ClampedArray(4) });
        if (property === "createPattern" || property === "createImageData") return () => null;
        if (property === "canvas") return { width: size.width, height: size.height, style: {} };
        if (property in target) return target[property];
        return () => undefined;
      },
      set() { return true; },
    });
  };
}

const errors = [];
const virtualConsole = new VirtualConsole();
virtualConsole.on("jsdomError", (error) => errors.push(`jsdom: ${error.message}`));
virtualConsole.on("error", (...args) => errors.push(`console.error: ${args.join(" ")}`));

const dom = new JSDOM(document_, {
  runScripts: "dangerously",
  pretendToBeVisual: true,
  url: "https://demo.local/",
  virtualConsole,
  beforeParse(window) {
    if (CHART_MODE) installCanvasStubs(window);
    window.ResizeObserver = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    };
    // jsdom không có fetch/Response; lấy bản của Node để lớp giả lập chạy được.
    window.fetch = globalThis.fetch;
    window.Response = globalThis.Response;
    window.Headers = globalThis.Headers;
    window.Request = globalThis.Request;
    if (!window.crypto?.randomUUID) {
      Object.defineProperty(window, "crypto", { value: globalThis.crypto, configurable: true });
    }
    window.matchMedia = window.matchMedia || (() => ({
      matches: false, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {},
    }));
  },
});

const { window } = dom;
const doc = window.document;
// Chỉ đọc phần ứng dụng dựng ra; <script> nhúng cũng nằm trong body.textContent.
const text = () => (doc.getElementById("root")?.textContent ?? "").replace(/\s+/g, " ");
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function waitFor(label, predicate, timeout = 15000) {
  const started = Date.now();
  while (Date.now() - started < timeout) {
    if (predicate()) return;
    await sleep(120);
  }
  throw new Error(`Quá hạn chờ: ${label}`);
}

const checks = [];
function expect(label, condition, detail = "") {
  checks.push({ label, ok: Boolean(condition), detail });
}

function navButtons() {
  return [...doc.querySelectorAll(".sidebar-nav .nav-item")];
}

async function openView(label) {
  const button = navButtons().find((item) => item.textContent.trim() === label);
  if (!button) throw new Error(`Không thấy mục điều hướng "${label}"`);
  button.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  await sleep(900);
}

try {
  await waitFor("ứng dụng dựng xong", () => doc.querySelector(".app-shell") != null);
  await waitFor("dashboard nạp xong", () => text().includes("Giá EIA tham chiếu mới nhất"));
  await sleep(1200);

  const overview = text();
  expect("tiêu đề trang tổng quan", overview.includes("mô hình xu hướng 5 phiên"));
  expect("có 8 mục điều hướng", navButtons().length === 8, `thấy ${navButtons().length}`);
  expect("KPI giá mới nhất hiển thị số", priceNeedle.test(overview), `chờ ${latestActual}`);
  expect("nhãn run mô hình", overview.includes(datasetName), `chờ ${datasetName}`);
  expect("trạng thái vận hành", overview.includes("Đang vận hành"));
  expect("khung biểu đồ tồn tại", doc.querySelector(".chart-canvas") != null);
  if (CHART_MODE) {
    await waitFor("ECharts vẽ xong", () => doc.querySelector(".chart-canvas canvas") != null, 8000);
    expect("ECharts dựng canvas với dữ liệu thật", doc.querySelector(".chart-canvas canvas") != null);
  }
  expect("bảng giá dự báo 5 phiên", overview.includes("T+5") || overview.includes("T+1"));
  expect("trợ lý AI có mặt", overview.includes("AI Agent") || overview.includes("Trợ lý"));
  expect("nhãn bản demo", doc.querySelector("#demo-badge-button") != null);

  const views = [
    ["Nguồn & dữ liệu", ["Ánh xạ", datasetName]],
    ["Chất lượng dữ liệu", ["Dòng dữ liệu", rowsNeedle]],
    ["Cấu hình mô hình", ["Chia dữ liệu theo thời gian", "Tập train (%)"]],
    ["Huấn luyện & backtest", ["LightGBM", "XGBoost", "Chia 70/15/15 theo thời gian", /\d+\/\d+ dòng test/]],
    ["Dự báo 5 phiên", ["T+1"]],
    ["AI Agent n8n / Đa mô hình", ["Gemini"]],
    ["Báo cáo & xuất", ["CSV", "JSON"]],
  ];
  for (const [label, needles] of views) {
    await openView(label);
    const body = text();
    expect(`mở được "${label}"`, body.length > 600, `${body.length} ký tự`);
    for (const needle of needles) {
      const found = needle instanceof RegExp ? needle.test(body) : body.includes(needle);
      expect(`"${label}" có "${needle}"`, found);
    }
  }

  // Trợ lý: bấm một câu hỏi gợi ý và chờ câu trả lời đã lưu sẵn.
  await openView("AI Agent n8n / Đa mô hình");
  const suggestion = [...doc.querySelectorAll("button")].find((item) =>
    item.textContent.trim() === "So sánh kết quả 3 mô hình");
  expect("có nút câu hỏi gợi ý", suggestion != null);
  if (suggestion) {
    suggestion.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
    await waitFor("trợ lý trả lời", () => /Backend fallback cục bộ|Hiệu suất trên tập xác thực/.test(text()), 12000);
    expect("trợ lý trả lời từ dữ liệu đã lưu", /đúng hướng \d|AUC 0/.test(text()));
  }

  await openView("Tổng quan");
  const replayButton = [...doc.querySelectorAll(".segmented-control button")].find((item) =>
    item.textContent.includes("Live"));
  expect("có nút chuyển chế độ Live", replayButton != null);
  if (replayButton) {
    replayButton.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
    await sleep(1400);
    expect("chế độ Live vẫn có dữ liệu", text().includes("Giá EIA tham chiếu mới nhất"));
  }
} catch (error) {
  expect(`chạy hết kịch bản (${error.message})`, false);
}

const fatal = errors.filter((message) => !/Not implemented|Could not parse CSS|canvas/i.test(message));
expect("không có lỗi runtime", fatal.length === 0, fatal.slice(0, 3).join(" | "));

let failed = 0;
for (const check of checks) {
  if (!check.ok) failed += 1;
  console.log(`${check.ok ? "PASS" : "FAIL"}  ${check.label}${check.detail ? ` — ${check.detail}` : ""}`);
}
console.log(`\n${checks.length - failed}/${checks.length} kiểm tra đạt`);
dom.window.close();
process.exit(failed === 0 ? 0 : 1);
