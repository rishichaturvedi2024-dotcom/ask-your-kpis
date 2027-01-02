import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
  // index.html is the only build input, so fixtures.html and src/dev never ship.
  // Nothing is inlined, so the page's security policy can refuse data: addresses.
  build: { assetsInlineLimit: 0, rollupOptions: { input: "index.html" } },
  test: {
    environment: "jsdom",
    setupFiles: "src/dev/test-setup.ts",
    restoreMocks: true,
  },
});
