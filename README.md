# introvertism

> **americaaa, fuck yeah**

A quiet, self-hosted local web workspace for keeping things organized, structured, and indoors without talking to anyone unnecessarily.

---

## Quick Peek

- **Frontend:** Vite + React 19 + TypeScript + Tailwind CSS v4 (`schedweave-frontend/`)
- **API & Worker:** Python 3.13 + FastAPI + PostgreSQL (`schedweave-backend/`)
- **Launcher:** Single-command local dev runner (`scripts/dev-full.mjs`)

## Workspace Scripts

```powershell
# Run the full local stack (API + background worker + web UI)
npm run dev:full

# Or run individual pieces
npm run dev:db
npm run dev:frontend
npm run dev:backend
npm run dev:worker

# Build & format frontend
npm run build
npm run format
```

## Docker Compose

Run the full containerized stack (PostgreSQL, automatic schema migration + encrypted seeding, FastAPI API, OR-Tools solver worker, and Nginx-served React frontend):

```powershell
docker compose up --build
```

- **Web UI:** `http://localhost:5173`
- **API & Swagger Docs:** `http://localhost:8000/docs`
- **PostgreSQL (host port):** `localhost:5433` (configurable via `.env.example` -> `.env`)

## Where Everything Lives

| Resource | Link |
|---|---|
| **Documentation Index & Architecture Overview** | [schedweave-docs/README.md](schedweave-docs/README.md) |
| **Initial Setup & Installation Guide** | [schedweave-docs/SETUP.md](schedweave-docs/SETUP.md) |
| **Step-by-Step App Tutorial** | [schedweave-docs/TUTORIAL.md](schedweave-docs/TUTORIAL.md) |
| **Technical Reference** | [schedweave-docs/ARCHITECTURE.md](schedweave-docs/ARCHITECTURE.md) |
