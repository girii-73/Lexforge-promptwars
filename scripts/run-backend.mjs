import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { resolveBackendPython } from "./dev.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");
const backendDir = path.join(rootDir, "backend");

const pythonBin = resolveBackendPython();
const args = process.argv.slice(2);
if (args.length === 0) {
  console.error("Usage: node scripts/run-backend.mjs <module> [args...]");
  process.exit(1);
}

const [tool, ...toolArgs] = args;
const result = spawnSync(pythonBin, ["-m", tool, ...toolArgs], {
  cwd: backendDir,
  stdio: "inherit",
});
process.exit(result.status ?? 1);
