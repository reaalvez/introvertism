/**
 * Standalone PostgreSQL startup script for SchedWeave.
 *
 * Usage:
 *   node scripts/start-postgres.mjs          # Start local PostgreSQL service (falls back to Docker Compose `db`)
 *   node scripts/start-postgres.mjs --docker # Explicitly start the PostgreSQL service from compose.yaml
 */

import { execFileSync, spawnSync } from "node:child_process";
import fs from "node:fs";
import net from "node:net";
import path from "node:path";

const rootDir = process.cwd();
const args = new Set(process.argv.slice(2));
const forceDocker = args.has("--docker");

/**
 * Read host and port from `schedweave-backend/.env` DATABASE_URL if present,
 * falling back to `127.0.0.1:5432` (or `5433` when using Compose).
 */
function resolveTargetEndpoint(isDocker) {
  const defaultPort = isDocker ? Number(process.env.POSTGRES_PORT || 5433) : 5432;
  const fallback = { host: "127.0.0.1", port: defaultPort };

  if (isDocker) return fallback;

  const backendEnvPath = path.join(rootDir, "schedweave-backend", ".env");
  if (!fs.existsSync(backendEnvPath)) return fallback;

  const raw = fs.readFileSync(backendEnvPath, "utf8");
  const match = raw.match(/^DATABASE_URL\s*=\s*(.+)$/m);
  if (!match) return fallback;

  try {
    const parsed = new URL(match[1].trim().replace(/^["']|["']$/g, ""));
    return {
      host: parsed.hostname || fallback.host,
      port: Number(parsed.port) || 5432,
    };
  } catch {
    return fallback;
  }
}

function checkTcpReady(host, port, timeoutMs = 1500) {
  return new Promise((resolve) => {
    const socket = net.createConnection({ host, port });
    const done = (ok) => {
      socket.destroy();
      resolve(ok);
    };
    socket.setTimeout(timeoutMs);
    socket.once("connect", () => done(true));
    socket.once("timeout", () => done(false));
    socket.once("error", () => done(false));
  });
}

async function waitForPort(host, port, attempts = 15, delayMs = 1000) {
  for (let i = 0; i < attempts; i += 1) {
    if (await checkTcpReady(host, port)) return true;
    await new Promise((r) => setTimeout(r, delayMs));
  }
  return false;
}

function runCommand(cmd, cmdArgs) {
  return spawnSync(cmd, cmdArgs, {
    cwd: rootDir,
    encoding: "utf8",
    stdio: "pipe",
  });
}

function startWindowsPostgres() {
  const psScript = [
    "$svc = Get-Service -Name '*postgres*' -ErrorAction SilentlyContinue | Select-Object -First 1;",
    "if (-not $svc) { exit 2 }",
    "if ($svc.Status -eq 'Running') { Write-Output ('RUNNING:' + $svc.Name); exit 0 }",
    "Start-Service -Name $svc.Name;",
    "Write-Output ('STARTED:' + $svc.Name);",
  ].join(" ");

  const res = runCommand("powershell.exe", ["-NoProfile", "-Command", psScript]);
  if (res.status === 2) return { found: false };
  if (res.status !== 0) {
    const errText = (res.stderr || res.stdout || "").trim();
    console.error(`Failed to start local Windows PostgreSQL service.\n${errText}`);
    console.error("Tip: Run PowerShell as Administrator or pass `--docker` to use Docker Compose.");
    process.exit(res.status ?? 1);
  }

  const line = (res.stdout || "").trim();
  const [state, serviceName] = line.split(":");
  if (state === "RUNNING") {
    console.log(`PostgreSQL service "${serviceName}" is already running.`);
  } else {
    console.log(`Started PostgreSQL service "${serviceName}".`);
  }
  return { found: true };
}

function startMacPostgres() {
  const list = runCommand("brew", ["services", "list"]);
  if (list.status !== 0) return { found: false };

  const match = (list.stdout || "")
    .split(/\r?\n/)
    .map((line) => line.trim().split(/\s+/))
    .find(([name]) => name && name.startsWith("postgresql"));

  if (!match) return { found: false };
  const [formula, status] = match;
  if (status === "started") {
    console.log(`Homebrew PostgreSQL service "${formula}" is already running.`);
    return { found: true };
  }

  const start = runCommand("brew", ["services", "start", formula]);
  if (start.status !== 0) {
    console.error((start.stderr || start.stdout || "").trim());
    process.exit(start.status ?? 1);
  }
  console.log(`Started Homebrew PostgreSQL service "${formula}".`);
  return { found: true };
}

function startLinuxPostgres() {
  const check = runCommand("systemctl", ["is-active", "postgresql"]);
  if (check.status === 0 && check.stdout.trim() === "active") {
    console.log('Systemd service "postgresql" is already active.');
    return { found: true };
  }

  const hasUnit = runCommand("systemctl", ["status", "postgresql"]);
  if (hasUnit.status === 4) return { found: false };

  const start = runCommand("sudo", ["systemctl", "start", "postgresql"]);
  if (start.status !== 0) {
    console.error((start.stderr || start.stdout || "").trim());
    process.exit(start.status ?? 1);
  }
  console.log('Started systemd service "postgresql".');
  return { found: true };
}

function startDockerPostgres() {
  const composeFile = path.join(rootDir, "compose.yaml");
  if (!fs.existsSync(composeFile)) {
    console.error("compose.yaml not found; cannot start PostgreSQL container.");
    process.exit(1);
  }

  try {
    execFileSync("docker", ["compose", "up", "-d", "db"], {
      cwd: rootDir,
      stdio: "inherit",
    });
  } catch (err) {
    console.error("Failed to start PostgreSQL via Docker Compose.");
    process.exit(err?.status ?? 1);
  }
}

async function main() {
  let usingDocker = forceDocker;

  if (!usingDocker) {
    const localResult =
      process.platform === "win32"
        ? startWindowsPostgres()
        : process.platform === "darwin"
          ? startMacPostgres()
          : startLinuxPostgres();

    if (!localResult.found) {
      console.log("No local PostgreSQL service detected; falling back to Docker Compose `db`...");
      usingDocker = true;
    }
  }

  if (usingDocker) {
    startDockerPostgres();
  }

  const { host, port } = resolveTargetEndpoint(usingDocker);
  const ready = await waitForPort(host, port);
  if (!ready) {
    console.error(`PostgreSQL did not become reachable at ${host}:${port} in time.`);
    process.exit(1);
  }

  console.log(`PostgreSQL is ready at ${host}:${port}.`);
}

main();
