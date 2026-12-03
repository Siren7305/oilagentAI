// Bản dựng dành riêng cho trang demo tĩnh (demo/build_demo_page.mjs).
//
// Khác bản dựng thường ở hai điểm: gộp mọi chunk vào một tệp IIFE (trang demo
// chỉ là một tệp HTML duy nhất, không có máy chủ để tải chunk động) và ghi kết
// quả ra demo/build. Mã nguồn ứng dụng không thay đổi.

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "../demo/build",
    emptyOutDir: true,
    sourcemap: false,
    cssCodeSplit: false,
    assetsInlineLimit: 0,
    rollupOptions: {
      output: {
        format: "iife",
        inlineDynamicImports: true,
        entryFileNames: "app.js",
        assetFileNames: "app.[ext]",
      },
    },
  },
});
