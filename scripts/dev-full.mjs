import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const rootDir = process.cwd();
const frontendDir = path.join(rootDir, "schedweave-frontend");
const backendDir = path.join(rootDir, "schedweave-backend");
const isWin = process.platform === "win32";

const venvPython = path.join(
  rootDir,
  ".venv",
  isWin ? "Scripts" : "bin",
  isWin ? "python.exe" : "python",
);
const pythonCmd = fs.existsSync(venvPython) ? venvPython : isWin ? "python" : "python3";

const viteBin = path.join(frontendDir, "node_modules", "vite", "bin", "vite.js");
if (!fs.existsSync(viteBin)) {
  console.error("Vite CLI not found. Run `npm --prefix schedweave-frontend install` first.");
  process.exit(1);
}

const backend = spawn(
  pythonCmd,
  [
    "-m",
    "uvicorn",
    "app.main:app",
    "--app-dir",
    "schedweave-backend",
    "--reload",
    "--host",
    "127.0.0.1",
    "--port",
    "8000",
  ],
  { stdio: "inherit", cwd: rootDir },
);

const worker = spawn(
  pythonCmd,
  ["-m", "app.worker.runner"],
  {
    stdio: "inherit",
    cwd: rootDir,
    env: {
      ...process.env,
      PYTHONPATH: backendDir,
    },
  },
);

// Spawn Node directly on Vite's JS entrypoint to avoid Windows `.cmd` EINVAL errors.
const frontend = spawn(process.execPath, [viteBin], {
  stdio: "inherit",
  cwd: frontendDir,
});

let shuttingDown = false;
function shutdown(code = 0) {
  if (shuttingDown) return;
  shuttingDown = true;
  if (!backend.killed) backend.kill();
  if (!worker.killed) worker.kill();
  if (!frontend.killed) frontend.kill();
  process.exit(code);
}

process.on("SIGINT", () => shutdown(0));
process.on("SIGTERM", () => shutdown(0));

backend.on("exit", (code) => {
  if (!shuttingDown) shutdown(code ?? 0);
});

worker.on("exit", (code) => {
  if (!shuttingDown) shutdown(code ?? 0);
});

frontend.on("exit", (code) => {
  if (!shuttingDown) shutdown(code ?? 0);
});
