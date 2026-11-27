# Initial Setup & Installation Guide

This guide walks through installing every prerequisite, configuring environment variables and encryption keys, initializing PostgreSQL, seeding the encrypted pilot dataset, and launching the full **SchedWeave** stack (`FastAPI API` + `OR-Tools Durable Worker` + `React/Vite Frontend`).

---

## 1. System Prerequisites & What to Install

Before cloning or running the project, install the following required tools:

| Component | Required Version | Purpose |
|---|---|---|
| **Python** | `3.13+` (`requires-python = ">=3.13"`) | Runs the FastAPI backend, AES-256-GCM crypto layer, OR-Tools CP-SAT/ALNS solver worker, and backend test suite. |
| **Node.js & npm** | `Node 22+` (`.mise.toml` pins `node = "22"`) | Runs the Vite 8 dev server, TypeScript compiler, Tailwind CSS v4 build, `oxfmt`, and the `dev:full` orchestrator. |
| **PostgreSQL** | `16+` (developed & documented for **PostgreSQL 19**) | Stores all encrypted domain payloads, blind indexes, hash-chained audit logs, schedule versions, and the durable solver job queue. |
| **Git** | Any modern release | Version control. |

### Installing Prerequisites on Windows (PowerShell)

1. **Python 3.13+:**
   ```powershell
   winget install Python.Python.3.13
   ```
   *(Ensure **"Add Python to PATH"** is checked if using the graphical installer from [python.org](https://www.python.org/downloads/).)*

2. **Node.js 22 LTS:**
   ```powershell
   winget install OpenJS.NodeJS.LTS
   ```
   *(Or use `mise` / `nvm-windows` with `schedweave-frontend/.mise.toml`.)*

3. **PostgreSQL (e.g., PostgreSQL 19):**
   Download from [postgresql.org/download/windows](https://www.postgresql.org/download/windows/) or install via `winget`:
   ```powershell
   winget install PostgreSQL.PostgreSQL.19
   ```
   Remember the `postgres` superuser password you choose during installation, and verify `psql.exe` / `createdb.exe` are available (typically under `C:\Program Files\PostgreSQL\19\bin`).

### Installing Prerequisites on macOS / Linux

- **macOS (Homebrew):**
  ```bash
  brew install python@3.13 node@22 postgresql@17
  brew services start postgresql@17
  ```
- **Ubuntu / Debian:**
  ```bash
  # Install Python 3.13 (via deadsnakes or system), Node.js 22 (NodeSource), and PostgreSQL
  sudo apt-get update && sudo apt-get install -y postgresql postgresql-contrib
  ```

Verify all tools are available:

```powershell
python --version   # Expect 3.13.x or higher
node --version     # Expect v22.x
npm --version
psql --version
```

---

## 2. Clone & Install Dependencies

Navigate to the repository root (`SchedWeave/`):

### 2.1 Python Virtual Environment & Backend Dependencies

> **Important:** `schedweave-backend/requirements.txt` only lists core HTTP/DB libraries (`fastapi`, `psycopg[binary]`, `cryptography`, `pydantic`, `uvicorn`, `httpx`). The **OR-Tools CP-SAT solver** (`ortools>=9.11.0`), **Excel import/export** (`openpyxl>=3.1.5`), and dev tools (`pytest`, `ruff`) are declared in `schedweave-backend/pyproject.toml` under `[project.optional-dependencies]`. Install the package in editable mode with `[dev,solver]` extras so everything works.

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".\schedweave-backend[dev,solver]"
```

**macOS / Linux:**
```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e "./schedweave-backend[dev,solver]"
```

Confirm OR-Tools and openpyxl are importable:
```powershell
.\.venv\Scripts\python.exe -c "import ortools, openpyxl, fastapi, psycopg, cryptography; print('All backend dependencies ready!')"
```

### 2.2 Frontend Node Dependencies

```powershell
npm --prefix schedweave-frontend install
```

---

## 3. Configure Environment Variables

### 3.1 Backend Configuration (`schedweave-backend/.env`)

Copy the example file:

```powershell
Copy-Item schedweave-backend\.env.example schedweave-backend\.env
```

Generate a fresh 32-byte AES-256-GCM master key:

```powershell
.\.venv\Scripts\python.exe -c "import os, base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

Edit `schedweave-backend/.env` and review every section:

```dotenv
# Application
APP_NAME=SchedWeave API
APP_ENV=development
APP_DEBUG=true
API_V1_PREFIX=/api/v1
DEFAULT_TIMEZONE=Asia/Manila
HOST=127.0.0.1
PORT=8000

# CORS (comma-separated origins for the Vite frontend)
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

# PostgreSQL connection (update user/password/host/port/db if needed)
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/schedweave
DB_CONNECT_TIMEOUT_SECONDS=5

# Data-at-rest encryption (AES-256-GCM)
# Paste your generated 32-byte base64url (or 64-char hex) key here:
DATA_ENCRYPTION_KEY_ID=v1
DATA_ENCRYPTION_KEY=<PASTE_GENERATED_KEY_HERE>
# Optional comma-separated older keys for zero-downtime key rotation:
# DATA_ENCRYPTION_KEYRING=v0=<OLD_KEY>
DATA_ENCRYPTION_KEYRING=

# Auth & security (use a long random secret outside local dev)
AUTH_SECRET_KEY=change-me-in-production
AUTH_ACCESS_TOKEN_EXPIRE_MINUTES=60

# Solver & durable worker runtime defaults
SOLVER_DEFAULT_TIME_LIMIT_SECONDS=300
SOLVER_MAX_TIME_LIMIT_SECONDS=900
SOLVER_REPAIR_TIME_LIMIT_SECONDS=180
SOLVER_MAX_WORKERS=8
WORKER_POLL_INTERVAL_SECONDS=2.0
WORKER_LEASE_SECONDS=60
```

> **Warning about `DATA_ENCRYPTION_KEY`:** Once you seed or save data into PostgreSQL, **do not change or lose `DATA_ENCRYPTION_KEY`** without adding the old key to `DATA_ENCRYPTION_KEYRING=v1=<old_key>` and incrementing `DATA_ENCRYPTION_KEY_ID=v2`. Otherwise existing encrypted rows will fail AES-256-GCM authentication.

### 3.2 Frontend Configuration (`schedweave-frontend/.env`, optional)

The Vite dev server already defaults to proxying `/api` to `http://127.0.0.1:8000` (`schedweave-frontend/vite.config.ts`). If you want to override the proxy target or API base URL:

```powershell
Copy-Item schedweave-frontend\.env.example schedweave-frontend\.env
```

Default contents:
```dotenv
VITE_API_BASE_URL=/api/v1
VITE_API_PROXY_TARGET=http://127.0.0.1:8000
```

---

## 4. Initialize PostgreSQL & Seed Encrypted Data

### 4.1 Create the `schedweave` Database

**Windows (PowerShell):**
```powershell
& "C:\Program Files\PostgreSQL\19\bin\createdb.exe" -U postgres schedweave
```
*(Adjust `19` if you installed PostgreSQL 16/17/18, or run `CREATE DATABASE schedweave;` inside `psql`.)*

**macOS / Linux:**
```bash
createdb -U postgres schedweave
```

### 4.2 Apply SQL Schema Migrations & Seed Pilot Data

`app.db.seed` automatically calls `apply_migrations()` (running `schedweave-backend/app/db/migrations/0001_initial_schema.sql` and tracking applied files in `schema_migrations`) and then idempotently inserts encrypted PRMSU Sta. Cruz pilot data—including a real OR-Tools Joint CP-SAT + Adaptive ALNS initial schedule!

**Windows (PowerShell):**
```powershell
$env:PYTHONPATH = "schedweave-backend"
.\.venv\Scripts\python.exe -m app.db.seed
```

**macOS / Linux:**
```bash
PYTHONPATH=schedweave-backend .venv/bin/python -m app.db.seed
```

*(Note: Because seeding runs the real OR-Tools solver to build realistic initial timetables and sample benchmark records, it can take ~15–40 seconds on first run.)*

### 4.3 Default Seeded Accounts

All seeded development accounts use the password **`SchedWeave!2026`** (hashed with PBKDF2-HMAC-SHA256, 600,000 iterations):

| Email | Role | Linked Scope | Intended Use |
|---|---|---|---|
| `admin@prmsu.edu.ph` | `Administrator` | Campus-wide | Full setup, solving, overrides, repair, publishing, exports |
| `coordinator@prmsu.edu.ph` | `Coordinator` | `CCIT` Department | Program/catalog/faculty prep, generation, review submission |
| `msantos@prmsu.edu.ph` | `Faculty` | `Dr. Maria Santos` | Faculty Self-Service Portal (schedule, preferences, change requests) |
| `researcher@prmsu.edu.ph` | `Researcher` | Read-only + Lab | Dashboard, Analytics, and Benchmark Lab paired-seed experiments |

---

## 5. Running the Application

SchedWeave runs as **three coordinated local processes**:
1. **FastAPI API Server** on `http://127.0.0.1:8000` (REST API + AES-256-GCM crypto + OpenAPI `/docs`)
2. **Durable Solver Worker** (`app.worker.runner`) polling PostgreSQL for `QUEUED` solver runs and benchmark experiments
3. **Vite Frontend Dev Server** on `http://localhost:5173`

### Option A: Single-Command Full Stack (Recommended)

From the repository root:

```powershell
npm run dev:full
```

`scripts/dev-full.mjs` automatically detects `.venv`, spawns FastAPI (`uvicorn`), spawns the background worker (`python -m app.worker.runner`), and starts Vite. Stopping it with `Ctrl+C` shuts down all three processes cleanly.

### Option B: Three Separate Terminals (for debugging logs)

**Terminal 1 — FastAPI Backend:**
```powershell
npm run dev:backend
```

**Terminal 2 — Durable OR-Tools Worker:**
```powershell
npm run dev:worker
```

**Terminal 3 — Vite Frontend:**
```powershell
npm run dev:frontend
```

Open **`http://localhost:5173`** in your browser. On the login screen, look for the green shield badge at the bottom confirming `AES-256-GCM · PostgreSQL (schedweave)`.

---

## 6. Verification Checklist

Run these checks after installation to confirm everything is healthy:

### 6.1 API & Database Health
With the backend running, visit or curl:
- `http://127.0.0.1:8000/api/v1/health` → confirms app health & active AES-256-GCM key ID.
- `http://127.0.0.1:8000/api/v1/health/db` → confirms live PostgreSQL connection.
- `http://127.0.0.1:8000/docs` → interactive Swagger / OpenAPI UI.

### 6.2 Frontend Type-Check & Production Build
```powershell
npx --prefix schedweave-frontend tsc -p schedweave-frontend/tsconfig.json --noEmit
npm run build
```

### 6.3 Backend Unit & Live DB Integration Tests
*(Requires PostgreSQL running and `.env` configured; tests will re-verify seeding, AES-256-GCM tamper detection, RBAC, OR-Tools solver/ALNS/repair/diagnostics, and `.xlsx`/`.csv` exports.)*

```powershell
$env:PYTHONPATH = "schedweave-backend"
.\.venv\Scripts\python.exe -m unittest discover -s schedweave-backend\tests -v
```

---

## 7. Troubleshooting

| Symptom | Likely Cause | Fix |
|---|---|---|
| **`502 Bad Gateway` or `"Cannot reach the SchedWeave API server"` in UI** | FastAPI is not running on port `8000`, or `VITE_API_PROXY_TARGET` doesn't match. | Start `npm run dev:backend` or `npm run dev:full`. Check `http://127.0.0.1:8000/api/v1/health`. |
| **Solver runs or Benchmark experiments stay `QUEUED` forever** | The background worker process (`app.worker.runner`) is not running. | Run `npm run dev:worker` (or use `npm run dev:full`). |
| **`ModuleNotFoundError: No module named 'ortools'` or `'openpyxl'`** | Installed `requirements.txt` without the `[solver]` extras from `pyproject.toml`. | Run `.\.venv\Scripts\python.exe -m pip install -e ".\schedweave-backend[dev,solver]"`. |
| **`psycopg.OperationalError: connection failed`** | PostgreSQL service isn't started, database `schedweave` doesn't exist, or `DATABASE_URL` credentials in `schedweave-backend/.env` are wrong. | Start PostgreSQL, run `createdb -U postgres schedweave`, and verify `DATABASE_URL`. |
| **`EncryptionError: Ciphertext authentication failed`** | `DATA_ENCRYPTION_KEY` in `.env` changed after rows were seeded. | Restore the original key, put old keys in `DATA_ENCRYPTION_KEYRING`, or drop/recreate the local dev DB and re-run `python -m app.db.seed`. |
| **`npm run dev:full` complains Vite CLI is missing** | Frontend `node_modules` not installed yet. | Run `npm --prefix schedweave-frontend install`. |
