import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
    css: true,
    testTimeout: 15_000,
    exclude: ["**/node_modules/**", "**/dist/**", "**/.codex-backups/**"],
  },
});
