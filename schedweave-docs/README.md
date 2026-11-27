# SchedWeave Documentation

> **Repository Camouflage Notice:** On the root landing page, this repository is titled **`introvertism`** with the description **`"americaaa, fuck yeah"`** as intentional camouflage.
>
> **What this project actually is:** **SchedWeave** is a full-stack **Hybrid Joint-Model CP-SAT + Adaptive Large Neighborhood Search (ALNS) Academic Class & Faculty Timetabling System with Minimal-Change Repair and Proof-Aware Infeasibility Diagnostics**, built for **PRMSU Sta. Cruz Campus**.

---

## Introduction

**SchedWeave** solves the university semester timetabling problem as a **single, unified constraint optimization problem** rather than splitting room/time placement and faculty assignment into disconnected manual spreadsheets or sequential stages.

At its core, SchedWeave combines:

1. **Joint Constraint Programming (`CP-SAT` via Google OR-Tools):** Simultaneously assigns **day/time slots**, **rooms**, and **qualified faculty** under exact non-overlap cliques (`H02`, `H03`, `H04`), room suitability & capacity (`H05`), faculty qualification, load caps, and max consecutive straight-hour limits (`H06`), permitted teaching windows (`H07`), pinned/closed blocks (`H08`), and split-session day/instructor coupling (`H09`).
2. **Adaptive Large Neighborhood Search (`ALNS`):** Post-optimizes an initial feasible CP-SAT incumbent across six destroy neighborhoods (`conflict_pressure`, `faculty_overload`, `room_bottleneck`, `temporal_block`, `random_diversification`, `disruption_anchored`) using roulette-wheel adaptive operator weights and exact CP-SAT subproblem repair, guaranteeing strictly monotonic feasibility and objective improvement.
3. **Minimal-Change Repair with Escalating Radius:** When a published schedule suffers a disruption (room closure, faculty unavailability, or blocked teaching day), SchedWeave repairs the timetable across escalating radii (`1` → `2` → `3`) while minimizing total moved classes and distinguishing **Forced** moves from **Ripple** adjustments.
4. **Proof-Aware Infeasibility Diagnostics:** Uses OR-Tools `AddAssumptions` and `SufficientAssumptionsForInfeasibility` alongside fast pre-solve capacity/qualification sanity checks—explicitly distinguishing mathematically proven `INFEASIBLE` cores from time-limited `UNKNOWN` outcomes.
5. **Independent Verification & Research Benchmark Harness:** Every candidate schedule—whether from Joint CP-SAT + ALNS, Phased CP-SAT baseline, Plain Genetic Algorithm baseline, Repair, or manual workspace edits—is independently verified (`H01`–`H10`) before review or publication, and can be benchmarked under paired seeds with reproducible `input_hash` and `policy_hash` snapshots.
6. **Application-Boundary AES-256-GCM Encryption:** All sensitive and domain records in PostgreSQL are encrypted at rest with per-row AAD binding (`schedweave|<table>|encrypted_payload|<id>`), HKDF-SHA256 derived keys, keyed HMAC-SHA256 blind indexes, PBKDF2-HMAC-SHA256 password hashing, HS256 JWT auth, and a SHA-256 hash-chained audit trail.

---

## Documentation Map

| Guide | Audience | What It Covers |
|---|---|---|
| **[Initial Setup & Installation](SETUP.md)** | Developers / Evaluators | Prerequisites (Python 3.13+, Node 22+, PostgreSQL 19), exact package installation (`ortools`, `openpyxl`, Vite/React), `.env` & AES-256-GCM key generation, DB migration & encrypted seeding, running the 3-process stack, and troubleshooting. |
| **[Complete Application Tutorial](TUTORIAL.md)** | Administrators, Coordinators, Faculty, Researchers | How the scheduling lifecycle works and step-by-step instructions for every page: Terms, Catalog (split vs. straight-block presets, Excel/CSV import), Faculty (availability, max straight hours, per-prof LEC/LAB overrides), Rooms, Constraints, Generation Console, Timetable Workspace, Minimal-Change Repair, Diagnostics, Analytics, Benchmark Lab, and Faculty Portal. |
| **[Technical & Algorithmic Architecture](ARCHITECTURE.md)** | Engineers / Thesis Panelists | Mathematical CP-SAT formulation, ALNS adaptive controller, repair escalating radius, assumption-core diagnostics, independent validator (`H01`–`H10`), baselines, AES-256-GCM envelope design, PostgreSQL schema, durable worker queue, and `/api/v1` endpoint reference. |
| **[Product Requirements Document v2.1](SchedWeave_PRD_v2.1.md)** | Stakeholders / Thesis Advisors | Full requirements specification (`FR-01`–`FR-19`, `FR-AUTH`–`FR-BEN`), governance, research conditions, and acceptance criteria. |

---

## High-Level System Architecture

```mermaid
flowchart LR
    UI["React 19 + Vite + Tailwind v4<br/>(schedweave-frontend, :5173)"]
    API["FastAPI REST API + RBAC + AES-256-GCM<br/>(schedweave-backend, :8000 /api/v1)"]
    DB[("PostgreSQL 19<br/>Encrypted Payloads + Blind Indexes<br/>+ Durable Job Queue")]
    WRK["Isolated OR-Tools Worker<br/>(app.worker.runner)<br/>CP-SAT · ALNS · Baselines"]

    UI -- "HTTPS/JSON + Bearer JWT + X-Term-Id" --> API
    API -- "psycopg 3 (AES-256-GCM + AAD)" --> DB
    WRK -- "FOR UPDATE SKIP LOCKED + Lease Heartbeat" --> DB
    WRK -- "IndependentScheduleValidator (H01-H10)" --> DB
```

---

## Repository Structure

```text
SchedWeave/ (camouflaged repo name: introvertism)
├── README.md                          # Camouflaged landing README ("americaaa, fuck yeah")
├── package.json                       # Root scripts: dev:full, dev:frontend, dev:backend, dev:worker, build
├── AGENTS.md / CLAUDE.md              # Workspace instructions for coding agents
├── scripts/
│   └── dev-full.mjs                   # Cross-platform launcher spawning FastAPI + Worker + Vite together
├── schedweave-docs/                   # Full technical documentation, setup, tutorial, and PRD
│   ├── README.md                      # This documentation hub & true project introduction
│   ├── SETUP.md                       # Complete installation & environment setup guide
│   ├── TUTORIAL.md                    # Complete end-to-end user & operator walkthrough
│   ├── ARCHITECTURE.md                # Solver, database, crypto, and API architecture reference
│   └── SchedWeave_PRD_v2.1.md         # Unified Product Requirements Document
├── schedweave-backend/                # FastAPI + PostgreSQL + OR-Tools CP-SAT/ALNS backend
│   ├── pyproject.toml                 # Python 3.13+ dependencies & [dev, solver] extras
│   ├── requirements.txt               # Core HTTP/DB runtime dependencies
│   ├── .env.example                   # Backend configuration template
│   ├── app/
│   │   ├── main.py                    # FastAPI app factory, CORS, X-Term-Id middleware, lifespan cipher
│   │   ├── core/                      # Settings, AES-256-GCM cipher, PBKDF2/HS256 JWT, RBAC, exceptions
│   │   ├── db/                        # psycopg 3 connection, SQL migrations, idempotent encrypted seeder
│   │   ├── schemas/                   # Pydantic v2 request/response contracts
│   │   ├── services/                  # Audit hash-chain, CSV/XLSX sanitization, DB helpers
│   │   ├── solver/                    # CP-SAT builder, ALNS, minimal-change repair, diagnostics, validator, baselines
│   │   ├── worker/                    # Durable PostgreSQL polling worker (solver runs & benchmark experiments)
│   │   └── api/routes/                # 19 modular /api/v1 routers
│   └── tests/                         # Crypto, live API integration, and solver engine unit tests
└── schedweave-frontend/               # React 19 + TypeScript + Vite 8 + Tailwind CSS v4 SPA
    ├── package.json
    ├── vite.config.ts                 # Proxies /api -> http://127.0.0.1:8000
    └── src/
        ├── api/                       # Typed API clients (auth, catalog, dashboard, operations, resources, schedules, terms)
        ├── components/                # AppShell, Sidebar, Topbar, PageRenderer, reusable UI primitives
        ├── config/                    # Navigation groups, page metadata, RBAC role allowlists, calendar helpers
        ├── hooks/                     # Auth state, URL/role-guarded page navigation, sidebar state
        └── pages/                     # 14 page modules (Login + 13 authenticated operational/research views)
```

---

## Role-Based Access Summary

| Role | Allowed Pages | Primary Responsibilities |
|---|---|---|
| **Administrator** | All 13 authenticated views | Full master data, policy approval, schedule generation, manual overrides, repair approval, official publication, exports, user/audit oversight. |
| **Coordinator** | All 13 authenticated views | Department/program catalog & faculty management, constraint drafting, generation, review submission, disruption repair. (Cannot unilaterally execute `Publish`.) |
| **Faculty** | `Faculty portal` | View personal schedule & cohort load, submit availability/preference brushes, submit encrypted change requests. |
| **Researcher** | `Dashboard`, `Analytics`, `Benchmark lab` | Inspect schedule KPIs, run paired-seed algorithm benchmarks (`joint_cpsat_alns`, `joint_cpsat`, `phased_cpsat`, `plain_ga`), export thesis CSV datasets. |

*(Backend RBAC in `app/core/security.py` also defines `Registrar`, `Student`, and `SystemAdmin` scopes for institutional expansion.)*

---

## Next Steps

- **Setting up for the first time?** Start with **[Initial Setup & Installation (SETUP.md)](SETUP.md)**.
- **Already running locally and want to learn how to use every feature?** Go to **[Complete Application Tutorial (TUTORIAL.md)](TUTORIAL.md)**.
- **Inspecting the CP-SAT/ALNS math, security model, or API contracts?** Read **[Technical & Algorithmic Architecture (ARCHITECTURE.md)](ARCHITECTURE.md)**.
