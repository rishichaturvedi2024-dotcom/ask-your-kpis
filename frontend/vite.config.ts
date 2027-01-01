import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
  // index.html is the only build input, so fixtures.html and src/dev never ship.
  build: { rollupOptions: { input: "index.html" } },
  test: {
    environment: "jsdom",
    setupFiles: "src/dev/test-setup.ts",
    restoreMocks: true,
  },
});
