import { defineConfig } from "@playwright/test";
import { env } from "node:process";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const api = "http://127.0.0.1:8015";
const frontend = "http://127.0.0.1:5185";

export default defineConfig({
  testDir: "./e2e",
  timeout: 45_000,
  use: {
    baseURL: frontend,
    launchOptions: { executablePath: env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || undefined },
  },
  webServer: [
    { command: "python -m uvicorn api.main:app --host 127.0.0.1 --port 8015", url: api + "/health", cwd: root,
      env: { GREENSCHED_API_TOKEN: "" } },
    { command: "npm run dev -- --host 127.0.0.1 --port 5185 --strictPort", url: frontend,
      env: { GREENSCHED_API_PROXY: api, VITE_API_BASE_URL: "/api" } },
  ],
});
