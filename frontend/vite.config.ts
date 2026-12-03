import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const config = {
  plugins: [react()],
  build: {
    outDir: "dist",
    sourcemap: false,
  },
};

export default defineConfig(config);
