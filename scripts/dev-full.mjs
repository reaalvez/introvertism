import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const rootDir = process.cwd();
const isWin = process.platform === "win32";

const venvPython = path.join(
  rootDir,
  ".venv",
  isWin ? "Scripts" : "bin",
  isWin ? "python.exe" : "python",
);
const pythonCmd = fs.existsSync(venvPython) ? venvPython : isWin ? "python" : "python3";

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

const frontend = spawn(
  isWin ? "npm.cmd" : "npm",
  ["--prefix", "schedweave-frontend", "run", "dev"],
  { stdio: "inherit", cwd: rootDir },
);

function shutdown(signal) {
  backend.kill(signal);
  frontend.kill(signal);
}

process.on("SIGINT", () => shutdown("SIGINT"));
process.on("SIGTERM", () => shutdown("SIGTERM"));

backend.on("exit", (code) => {
  if (code && code !== 0) {
    frontend.kill();
    process.exit(code);
  }
});

frontend.on("exit", (code) => {
  backend.kill();
  process.exit(code ?? 0);
});
