import { defineConfig, devices } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const backendDir = path.resolve(__dirname, "..", "backend");
const winPython = path.join(backendDir, ".venv", "Scripts", "python.exe");
const posixPython = path.join(backendDir, ".venv", "bin", "python");
const backendPython = fs.existsSync(winPython)
  ? winPython
  : fs.existsSync(posixPython)
    ? posixPython
    : "python";

export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: false,
  retries: 0,
  timeout: 45_000,
  reporter: "list",
  use: {
    baseURL: "http://localhost:3000",
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command: `"${backendPython}" -m uvicorn app.main:app --host 127.0.0.1 --port 8000`,
      cwd: backendDir,
      url: "http://127.0.0.1:8000/api/health",
      reuseExistingServer: true,
      timeout: 30_000,
    },
    {
      command: "npm run dev -- --port 3000",
      cwd: __dirname,
      url: "http://127.0.0.1:3000",
      reuseExistingServer: true,
      timeout: 60_000,
    },
  ],
});
