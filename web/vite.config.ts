import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

const configuredBase = process.env.VITE_BASE_URL?.trim();
const base = configuredBase
  ? configuredBase.endsWith("/")
    ? configuredBase
    : `${configuredBase}/`
  : "/";

export default defineConfig({
  base,
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: true,
    restoreMocks: true,
  },
});
