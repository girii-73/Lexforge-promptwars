import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { resolveBackendPython } from "./dev.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");
const backendDir = path.join(rootDir, "backend");
const frontendDir = path.join(rootDir, "frontend");
const pythonBin = resolveBackendPython();
const isWin = process.platform === "win32";

function runStep(step) {
  if (step.useNpm && isWin) {
    return spawnSync("cmd.exe", ["/c", "npm.cmd", ...step.args], {
      cwd: step.cwd,
      stdio: "inherit",
    });
  }
  return spawnSync(step.cmd, step.args, {
    cwd: step.cwd,
    stdio: "inherit",
  });
}

const steps = [
  {
    name: "Starter corpus verbatim verification (scripts/verify_corpus.py)",
    cmd: pythonBin,
    args: ["scripts/verify_corpus.py"],
    cwd: rootDir,
    useNpm: false,
  },
  {
    name: "Backend format check (ruff format)",
    cmd: pythonBin,
    args: ["-m", "ruff", "format", "--check", "app", "tests"],
    cwd: backendDir,
    useNpm: false,
  },
  {
    name: "Backend lint (ruff check)",
    cmd: pythonBin,
    args: ["-m", "ruff", "check", "app", "tests"],
    cwd: backendDir,
    useNpm: false,
  },
  {
    name: "Backend typecheck (mypy strict)",
    cmd: pythonBin,
    args: ["-m", "mypy", "app"],
    cwd: backendDir,
    useNpm: false,
  },
  {
    name: "Backend unit, integration & benchmark tests (pytest)",
    cmd: pythonBin,
    args: ["-m", "pytest", "--cov=app", "--cov-report=term-missing"],
    cwd: backendDir,
    useNpm: false,
  },
  {
    name: "Frontend TypeScript check",
    cmd: "npm",
    args: ["run", "typecheck"],
    cwd: frontendDir,
    useNpm: true,
  },
  {
    name: "Frontend ESLint check",
    cmd: "npm",
    args: ["run", "lint"],
    cwd: frontendDir,
    useNpm: true,
  },
  {
    name: "Frontend Prettier check",
    cmd: "npm",
    args: ["run", "format:check"],
    cwd: frontendDir,
    useNpm: true,
  },
  {
    name: "Frontend unit & accessibility tests (vitest + jest-axe)",
    cmd: "npm",
    args: ["test"],
    cwd: frontendDir,
    useNpm: true,
  },
  {
    name: "End-to-end smoke + axe accessibility test (Playwright)",
    cmd: "npm",
    args: ["run", "test:e2e"],
    cwd: frontendDir,
    useNpm: true,
  },
];

for (let i = 0; i < steps.length; i += 1) {
  const step = steps[i];
  console.log(`\n=== [${i + 1}/${steps.length}] ${step.name} ===`);
  const res = runStep(step);
  if (res.status !== 0) {
    console.error(`\nFAILED at [${i + 1}/${steps.length}] ${step.name}`);
    process.exit(res.status ?? 1);
  }
}

console.log("\nAll checks, unit tests, coverage, lint, typecheck, and E2E accessibility tests PASSED.");
