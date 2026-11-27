# SchedWeave Technical & Algorithmic Architecture Reference

This document details the optimization engines, independent validation layer, security architecture, database schema, durable job queue, and REST API surface implemented in **SchedWeave**.

---

## 1. Optimization & Solver Architecture (`schedweave-backend/app/solver/`)

All solver components operate strictly on immutable, decrypted in-memory DTOs (`InstanceDTO`, `MeetingRequirementDTO`, `FacultyDTO`, `RoomDTO`, `PlacementDTO` defined in `app/solver/dto.py`) loaded by `load_term_instance` (`app/solver/db_loader.py`). They have **zero direct coupling to FastAPI or PostgreSQL**.

### 1.1 Variable Contact-Hour & Split-Session Resolution

`resolve_meeting_hours_and_slots(meeting, faculty, slot_granularity_minutes=30)` supports:
- **Course-level defaults:** `default_lecture_hours`, `default_lab_hours`, `duration_slots`.
- **Per-professor overrides (`faculty.course_hour_overrides`):** If an instructor has a custom `(lecture_hours, lab_hours)` tuple for `meeting.course_id`, duration dynamically adapts per `(meeting, faculty)` assignment.
- **Split weekly sessions:** If `weekly_count > 1` (e.g., `2 × 1h` or `2 × 1.5h`), each session is modeled as its own `MeetingRequirementDTO` linked by `offering_id`, with `H09` requiring distinct days and `same_faculty_required` coupling.
- **Continuous straight blocks:** Supports 30-minute granularity up to 9-hour continuous blocks (`18` half-hour slots), bounded per instructor by `faculty.max_consecutive_hours`.

### 1.2 Joint CP-SAT Model (`app/solver/model_builder.py`)

`JointCPSATModelBuilder` solves time, room, and faculty simultaneously using Google OR-Tools `cp_model.CpModel`:

- **Decision Variables:**
  - `time_vars[(mid, day, start)]` ∈ `{0, 1}` — meeting starts at `(day, start)`
  - `room_vars[(mid, room_id)]` ∈ `{0, 1}` — assigned room (`None` for `Online` modality)
  - `fac_vars[(mid, fid)]` ∈ `{0, 1}` — assigned qualified instructor
  - `unassigned_vars[mid]` ∈ `{0, 1}` — optional if `allow_partial` or non-mandatory (penalized by `1,000,000`)
  - `moved_vars[mid]` ∈ `{0, 1}` — active when `baseline` is supplied in minimal-change repair mode
- **Static Domain Pruning:**
  - `H05`: Filters rooms by `capacity >= expected_size` and matching `required_room_type` (unless `Online`).
  - `H06`: Filters faculty by `course_id in qualified_course_ids`, `(max_units - deloading_units) >= units`, and `effective_duration <= max_consecutive_hours * 2`.
  - `H07` / `H08`: Enforces `pinned_placement` or `frozen_meeting_ids`, operating-hour bounds (`start + dur <= slots_per_day`), room `blocked_slots`, and faculty `hard_unavailable_slots`.
- **Exact Overlap Cliques (`AddAtMostOne`):**
  - `H02` (Room), `H03` (Faculty), `H04` (Section) intervals are expanded across every occupied half-hour slot `(resource_id, day, h)` into `AddAtMostOne` cliques.
  - Lower-bound linearizations (`active >= a + b - 1`) keep model size compact while exact `AddAtMostOne` cliques forbid overlaps.
- **Faculty Load & Consecutive Hours (`H06`) and Split Coupling (`H09`):**
  - Scaled integer unit load (`round(units * 10)`) capped by `round((max_units - deloading_units) * 10)`.
  - Sliding-window consecutive-hour cap across half-hour slots per `(faculty, day)` when `max_consecutive_hours * 2 < slots_per_day`.
  - Split meetings of the same `offering_id` enforce at most one meeting per `day_index` and identical `faculty_id` when `same_faculty_required` is true.
- **Warm Starts:** Accepts `hints: tuple[PlacementDTO, ...]` via `model.AddHint(...)`.

### 1.3 Adaptive ALNS (`app/solver/alns.py`)

`AdaptiveALNSImprover` refines an initial feasible CP-SAT incumbent (`ALNSConfig`):

- **Six Destroy Operators (`DestroyOperator`):**
  1. `CONFLICT_PRESSURE` — targets meetings with highest faculty `slot_disutilities`.
  2. `FACULTY_OVERLOAD` — targets the busiest instructors' assignments.
  3. `ROOM_BOTTLENECK` — prioritizes high-utilization / Laboratory rooms.
  4. `TEMPORAL_BLOCK` — destroys all movable meetings on a sampled day (plus diversification fill).
  5. `RANDOM_DIVERSIFICATION` — uniform random sample of movable meetings.
  6. `DISRUPTION_ANCHORED` — selects an anchor meeting and destroys neighbors sharing its day, room, or faculty.
- **Adaptive Roulette-Wheel Controller:**
  - `initial_weight = 1.0`, `weight_floor = 0.1`, `decay_alpha = 0.8`, `update_interval_iterations = 5`.
  - Reward tiers: Global best (`5`), Improving current (`3`), Accepted non-improving (`1`), Rejected (`0`).
- **Repair & Acceptance:**
  - Non-destroyed meetings are frozen (`frozen_meeting_ids`), and `JointCPSATModelBuilder.solve(...)` optimizes the destroyed neighborhood within `subproblem_time_limit_seconds`.
  - Candidate is independently verified by `IndependentScheduleValidator`.
  - Strictly monotonic lexicographic global-best tracking (`ObjectiveComponents.lexicographic_key()`):
    `(unassigned_count, relaxable_violations, moved_events, total_soft_penalty)`.

### 1.4 Minimal-Change Repair (`app/solver/repair.py`)

`MinimalChangeRepairEngine` takes a `RepairSpec(baseline_placements, frozen_meeting_ids, disrupted_meeting_ids, max_moved_events, initial_radius=1, max_radius=3)`:

- **Escalating Radius:**
  - **Radius 1:** Only `disrupted_meeting_ids` may move.
  - **Radius 2:** `disrupted_meeting_ids` + non-frozen meetings sharing a room, faculty, or day with a disrupted meeting.
  - **Radius 3:** All non-frozen, non-pinned meetings may ripple.
- **Move Classification (`classify_moves`):** Labels every modified placement as **`Forced`** (in `disrupted_meeting_ids`) or **`Ripple`** (discretionary neighbor relocation).

### 1.5 Proof-Aware Infeasibility Diagnostics (`app/solver/diagnostics.py`)

`InfeasibilityDiagnosticEngine`:
1. Runs `IndependentScheduleValidator.run_presolve_sanity_checks(instance)` (missing qualified faculty, missing suitable rooms, room-type pigeonhole deficit, aggregate faculty unit deficit).
2. Builds an assumption-annotated OR-Tools CP-SAT model using `model.AddAssumptions([a_h05, a_h06_qual, a_h06_load, a_h07, a_h08])`.
3. On `cp_model.INFEASIBLE`, calls `solver.SufficientAssumptionsForInfeasibility()` to extract a minimal/sufficient conflict core (`PROVEN_CORE`) and generates ranked `CandidateRelaxation` suggestions.
4. On `cp_model.UNKNOWN`, reports `UNKNOWN_TIME_LIMIT` without ever claiming mathematical proof of infeasibility.

### 1.6 Independent Hard-Constraint Validator (`app/solver/validator.py`)

`IndependentScheduleValidator.validate_schedule(instance, placements, allow_partial=False)` checks `H01`–`H10` completely independently of CP-SAT variables:
- `H01` Mandatory meeting assignment
- `H02` Room interval exclusivity
- `H03` Faculty interval exclusivity & hard unavailability slots
- `H04` Section cohort interval exclusivity
- `H05` Room capacity & `required_room_type` suitability (except `Online`)
- `H06` Faculty qualification, unit load cap (`max_units - deloading_units`), and max consecutive straight hours
- `H07` Permitted teaching days, allowed start slots, and campus operating-hour bounds
- `H08` Pinned placements and room `blocked_slots`
- `H09` Split-session distinct days & same-faculty consistency per offering
- `H10` Unique logical placement per `meeting_id`

### 1.7 Research Baselines (`app/solver/baselines/`)

- **Condition B — `PhasedCPSATBaseline` (`phased_cpsat.py`):** Phase 1 solves `(day, start_slot, room)` using `IntervalVar` + `AddNoOverlap` ignoring faculty; Phase 2 fixes time/room placements and attempts to assign qualified faculty. Demonstrates staged-scheduling failures vs. Joint CP-SAT.
- **Condition C — `PlainGeneticAlgorithmBaseline` (`plain_ga.py`):** Constraint-aware genetic algorithm (`population_size`, `max_generations`, `mutation_rate`) evaluating solutions via `IndependentScheduleValidator` and `ScheduleQualityEvaluator`.

---

## 2. Security, Cryptography & RBAC (`schedweave-backend/app/core/`)

### 2.1 Application-Boundary AES-256-GCM (`app/core/crypto.py`)
- **Key Derivation:** HKDF-SHA256 derives isolated subkeys from `DATA_ENCRYPTION_KEY`:
  - Data Encryption Key (`DEK`) for AES-256-GCM
  - Blind Index Key for keyed HMAC-SHA256 lookups
- **Envelope & AAD:** Every encrypted cell uses a fresh 96-bit CSPRNG nonce (`os.urandom(12)`) and authenticates `AAD = schedweave|<table>|<column>|<record_id>` so ciphertext cannot be moved across rows or columns undetected.
- **Key Rotation:** `DATA_ENCRYPTION_KEY_ID` + `DATA_ENCRYPTION_KEYRING` allow decrypting historical ciphertexts encrypted under older key IDs while writing new ciphertexts with the active key.
- **Blind Indexes:** Exact-match lookups and SQL `UNIQUE` constraints (`users.email_blind_idx`, `courses.code_blind_idx`, `rooms.code_blind_idx`, `terms.code_blind_idx`, `programs.code_blind_idx`, `sections.name_blind_idx`) use keyed HMAC-SHA256 without storing plaintext identifiers.

### 2.2 Authentication, RBAC & Audit Trail
- **Passwords:** PBKDF2-HMAC-SHA256 (`600,000` iterations, 16-byte random salt, constant-time `hmac.compare_digest`).
- **Tokens:** Signed `HS256` JWT Bearer tokens (`app/core/auth_tokens.py`) verified on every protected endpoint via `get_current_principal` (`app/api/deps.py`).
- **Server-Side RBAC:** Route dependencies `CurrentPrincipalDep`, `AdminOrCoordinatorDep`, `AdminOnlyDep`, and `ResearcherOrAdminDep` enforce `403 FORBIDDEN` on unauthorized roles.
- **Immutable Audit Chain:** `audit_events` maintains `old_hash` → `new_hash` SHA-256 chaining alongside encrypted event details.

---

## 3. Database & Durable Worker Queue (`app/db/`, `app/worker/runner.py`)

### 3.1 PostgreSQL Schema (`0001_initial_schema.sql`)

| Domain | Tables |
|---|---|
| **Identity & RBAC** | `users`, `departments`, `role_assignments` |
| **Calendar & Catalog** | `terms`, `academic_days`, `programs`, `courses`, `sections`, `offerings`, `meeting_requirements` |
| **Faculty & Rooms** | `faculty`, `faculty_qualifications`, `faculty_preferences`, `faculty_change_requests`, `rooms`, `room_unavailability` |
| **Policies & Snapshots** | `policies`, `policy_rules`, `schedule_instances` |
| **Solver & Versions** | `solver_runs`, `run_metrics`, `schedule_versions`, `schedule_events` |
| **Repair & Diagnostics** | `disruptions`, `repair_changes`, `infeasibility_diagnostics` |
| **Governance & Lab** | `reviews_approvals`, `audit_events`, `import_batches`, `export_artifacts`, `experiments`, `benchmark_results`, `notifications`, `schema_migrations` |

### 3.2 Durable Worker Loop (`app/worker/runner.py`)

`app.worker.runner` polls PostgreSQL (`WORKER_POLL_INTERVAL_SECONDS = 2.0`):
- Claims `QUEUED` (or lease-expired `RUNNING`) jobs from `solver_runs` using `SELECT ... FOR UPDATE SKIP LOCKED LIMIT 1`.
- Sets `lease_owner` and `lease_expires_at` (`WORKER_LEASE_SECONDS = 60`), renewing the lease on each `on_checkpoint` write to `run_metrics`.
- Checks `cancel_requested` between checkpoints; if set, safely halts with status `CANCELLED`.
- Runs `IndependentScheduleValidator` on completion; only `OPTIMAL` or `FEASIBLE` outcomes that pass `report.is_valid` persist a new `Draft` `schedule_version`. Invalid candidates are downgraded to `UNKNOWN`.
- Also claims `Queued` paired-seed `experiments`, executes each `(algorithm, seed)` pair, validates results, and writes encrypted `benchmark_results`.

---

## 4. API Endpoint Reference (`/api/v1`)

All endpoints (except `/`, `/api/v1/health*`, and `/api/v1/auth/login`) require `Authorization: Bearer <token>` and honor the optional `X-Term-Id` header for term context switching.

| Router Tag | Key Endpoints |
|---|---|
| **Health** | `GET /health`, `GET /health/db` |
| **Auth** | `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` |
| **Dashboard** | `GET /dashboard/overview`, `GET /dashboard/readiness`, `GET /dashboard/activity` |
| **Terms** | `GET /terms`, `POST /terms`, `GET /terms/{term_id}`, `PUT /terms/{term_id}`, `GET /terms/{term_id}/instances`, `POST /terms/{term_id}/instances` |
| **Catalog** | `GET /catalog/departments`, `GET/POST /catalog/programs`, `GET/POST /catalog/courses`, `PATCH /catalog/courses/{course_id}`, `GET/POST /catalog/sections`, `GET/POST /catalog/offerings`, `PATCH /catalog/offerings/{offering_id}` |
| **Imports** | `POST /imports/preview`, `POST /imports/commit` |
| **Faculty** | `GET/POST /faculty`, `PUT /faculty/{id}/qualifications`, `PUT /faculty/{id}/course-hours`, `PUT /faculty/{id}/preferences`, `GET /faculty/requests`, `POST /faculty/requests/{id}/review` |
| **Rooms** | `GET/POST /rooms`, `POST /rooms/{room_id}/unavailability` |
| **Policies** | `GET/POST /policies`, `POST /policies/{policy_id}/approve` |
| **Solver Runs** | `GET/POST /solver-runs`, `GET /solver-runs/{run_id}`, `POST /solver-runs/{run_id}/cancel`, `GET /solver-runs/{run_id}/metrics` |
| **Schedules** | `GET /schedules/versions`, `GET /schedules/active`, `GET /schedules/active/detail`, `GET /schedules/{version_id}`, `POST /schedules/{version_id}/overrides`, `POST /schedules/{version_id}/submit-review`, `POST /schedules/{version_id}/approve`, `POST /schedules/{version_id}/publish` |
| **Repairs** | `GET/POST /disruptions`, `POST /repairs`, `GET /repairs/{run_id}/diff`, `POST /repairs/{run_id}/approve` |
| **Diagnostics** | `GET /diagnostics/active/summary`, `POST /diagnostics/precheck/{term_id}`, `GET /diagnostics/{term_id}/conflicts`, `GET /diagnostics/{term_id}/relaxations`, `POST /diagnostics/{term_id}/diagnose` |
| **Analytics** | `GET /analytics/summary`, `GET /analytics/workload`, `GET /analytics/room-utilization`, `GET /analytics/conflict-heatmap` |
| **Experiments** | `GET/POST /experiments`, `POST /experiments/{id}/cancel`, `GET /experiments/{id}/results` |
| **Exports** | `GET /exports/{version_id}.xlsx`, `GET /exports/{version_id}/download.xlsx`, `GET /exports/{version_id}/download.csv`, `GET /exports/experiments/{id}.csv`, `GET /exports/experiments/{id}/download.csv` |
| **Faculty Portal** | `GET /portal/schedule`, `GET /portal/workload`, `GET/PUT /portal/preferences`, `GET/POST /portal/requests` |
| **Audit & Search** | `GET /audit/events`, `GET /notifications`, `POST /notifications/{id}/read`, `GET /search?q=...` |
