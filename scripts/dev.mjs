import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");
const backendDir = path.join(rootDir, "backend");
const frontendDir = path.join(rootDir, "frontend");

export function resolveBackendPython() {
  const candidates =
    process.platform === "win32"
      ? [
          path.join(backendDir, ".venv", "Scripts", "python.exe"),
          "python",
        ]
      : [
          path.join(backendDir, ".venv", "bin", "python"),
          "python3",
          "python",
        ];

  for (const candidate of candidates) {
    if (candidate.includes(path.sep)) {
      if (fs.existsSync(candidate)) {
        return candidate;
      }
    } else {
      return candidate;
    }
  }
  return "python";
}

function prefixStream(stream, prefix, target) {
  let buffer = "";
  stream.on("data", (chunk) => {
    buffer += chunk.toString();
    const lines = buffer.split(/\r?\n/);
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      if (line.length > 0) {
        target.write(`${prefix} ${line}\n`);
      }
    }
  });
  stream.on("end", () => {
    if (buffer.length > 0) {
      target.write(`${prefix} ${buffer}\n`);
    }
  });
}

function terminateChild(child) {
  if (!child || child.killed || child.exitCode !== null) {
    return;
  }
  if (process.platform === "win32" && child.pid) {
    spawn("taskkill", ["/pid", String(child.pid), "/T", "/F"], {
      stdio: "ignore",
    });
  } else {
    child.kill("SIGTERM");
  }
}

function main() {
  const pythonBin = resolveBackendPython();

  console.log("Starting LexForge backend (http://localhost:8000) and frontend (http://localhost:3000)...");

  const backend = spawn(
    pythonBin,
    ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
    {
      cwd: backendDir,
      env: { ...process.env, PYTHONUNBUFFERED: "1" },
      stdio: ["ignore", "pipe", "pipe"],
    }
  );

  const frontend =
    process.platform === "win32"
      ? spawn("cmd.exe", ["/c", "npm.cmd", "run", "dev", "--", "--port", "3000"], {
          cwd: frontendDir,
          env: { ...process.env },
          stdio: ["ignore", "pipe", "pipe"],
        })
      : spawn("npm", ["run", "dev", "--", "--port", "3000"], {
          cwd: frontendDir,
          env: { ...process.env },
          stdio: ["ignore", "pipe", "pipe"],
        });

  prefixStream(backend.stdout, "[backend]", process.stdout);
  prefixStream(backend.stderr, "[backend]", process.stderr);
  prefixStream(frontend.stdout, "[frontend]", process.stdout);
  prefixStream(frontend.stderr, "[frontend]", process.stderr);

  let shuttingDown = false;
  const shutdown = (exitCode = 0) => {
    if (shuttingDown) return;
    shuttingDown = true;
    terminateChild(backend);
    terminateChild(frontend);
    setTimeout(() => process.exit(exitCode), 300);
  };

  process.on("SIGINT", () => shutdown(0));
  process.on("SIGTERM", () => shutdown(0));

  backend.on("exit", (code) => {
    if (!shuttingDown) {
      console.error(`[backend] exited unexpectedly with code ${code ?? 1}`);
      shutdown(code ?? 1);
    }
  });

  frontend.on("exit", (code) => {
    if (!shuttingDown) {
      console.error(`[frontend] exited unexpectedly with code ${code ?? 1}`);
      shutdown(code ?? 1);
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  main();
}
