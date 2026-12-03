/*
 * Gộp bản dựng React + dữ liệu đã sinh sẵn thành một tệp HTML duy nhất.
 *
 *   1. node demo/build_demo_page.mjs            -> demo/oil-agent-demo.html
 *   2. node demo/build_demo_page.mjs --report   -> demo/bao-cao-run.html
 *
 * Chạy trước:
 *   python demo/generate_demo_data.py
 *   (trong frontend) npx vite build --config vite.config.demo.ts
 */

import { readFileSync, writeFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const BUILD = join(HERE, "build");

const read = (path) => readFileSync(path, "utf8");

/** Nhúng chuỗi vào <script> mà không để chuỗi tự đóng thẻ. */
function scriptSafe(text) {
  return text
    .replaceAll("</script", "<\\/script")
    .replaceAll("\u2028", "\\u2028")
    .replaceAll("\u2029", "\\u2029")
    .replaceAll("\ufffd", "\\ufffd");
}

function buildDemoPage() {
  const data = JSON.parse(read(join(HERE, "demo-data.json")));
  // Ba tệp xuất chỉ dùng cho bản báo cáo rời; bỏ khỏi trang để nhẹ hơn 1,3 MB.
  delete data.workbench.exports;

  const reportUrl = process.env.DEMO_REPORT_URL || "";
  const parts = [
    "<title>Dự báo Giá Dầu Thế Giới</title>",
    '<meta name="description" content="Bản demo tĩnh của ứng dụng dự báo giá dầu, chạy trên bộ dữ liệu ABCD.xlsx với kết quả do backend thật của dự án tính ra." />',
    `<style>\n${read(join(BUILD, "app.css"))}\n</style>`,
    `<style>\n${read(join(HERE, "demo-styles.css"))}\n</style>`,
    '<div id="root"></div>',
    `<script>\nwindow.__DEMO_REPORT_URL__ = ${JSON.stringify(reportUrl)};\nwindow.__DEMO_DATA__ = JSON.parse(${scriptSafe(
      JSON.stringify(JSON.stringify(data)),
    )});\n</script>`,
    `<script>\n${scriptSafe(read(join(HERE, "mock-api.js")))}\n</script>`,
    `<script>\n${scriptSafe(read(join(BUILD, "app.js")))}\n</script>`,
  ];
  const out = join(HERE, "oil-agent-demo.html");
  writeFileSync(out, parts.join("\n"), "utf8");
  return out;
}

/**
 * Báo cáo do backend xuất ra là một tài liệu HTML hoàn chỉnh. Trang Artifact tự
 * bọc <html>/<head>/<body> nên ở đây chỉ giữ lại tiêu đề, phần <style> và nội
 * dung <body>.
 */
function buildReportPage() {
  const data = JSON.parse(read(join(HERE, "demo-data.json")));
  const html = data.workbench?.exports?.html;
  if (!html) throw new Error("demo-data.json chưa có workbench.exports.html");

  const title = html.match(/<title>([\s\S]*?)<\/title>/i)?.[1]?.trim() ?? "Báo cáo run";
  const styles = [...html.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/gi)].map((match) => match[1]);
  const body = html.match(/<body[^>]*>([\s\S]*?)<\/body>/i)?.[1] ?? html;

  // Báo cáo được chia sẻ độc lập nên phải tự nói rõ nguồn gốc số liệu.
  const notice = '<div class="demo-notice"><strong>Bản demo</strong> — báo cáo do backend của dự án '
    + 'xuất ra từ một run huấn luyện thật trên bộ dữ liệu ABCD.xlsx (2.194 phiên, 02/01/2018 – 29/05/2026).</div>';
  const noticeStyle = ".demo-notice{max-width:1080px;margin:18px auto -10px;padding:12px 16px;"
    + "border:1px solid #e0c169;border-radius:8px;background:#fff8e6;color:#6b4e00;"
    + "font:13px/1.55 Arial,sans-serif}.demo-notice strong{color:#6b4e00}";

  const parts = [
    `<title>${title}</title>`,
    '<meta name="description" content="Báo cáo phân tích do backend của dự án xuất ra cho một run huấn luyện trên bộ dữ liệu ABCD.xlsx." />',
    ...styles.map((style) => `<style>\n${style}\n</style>`),
    `<style>${noticeStyle}</style>`,
    notice,
    body.trim(),
  ];
  const out = join(HERE, "bao-cao-run.html");
  writeFileSync(out, parts.join("\n"), "utf8");
  return out;
}

const out = process.argv.includes("--report") ? buildReportPage() : buildDemoPage();
console.log(`${out} — ${(statSync(out).size / 1024 / 1024).toFixed(2)} MB`);
