# SchedWeave Complete Application Tutorial

This tutorial explains **how SchedWeave works end-to-end** and walks you through **how to use every page and workflow** in the application.

---

## How SchedWeave Works (Mental Model)

Unlike spreadsheet-based scheduling tools where you drag boxes first and hunt for clashes afterward, SchedWeave enforces a reproducible, cryptographically auditable optimization pipeline:

```mermaid
flowchart TD
    A["1. Configure Term & Master Data<br/>(Terms, Programs/Courses/Sections/Offerings, Faculty, Rooms)"] --> B["2. Tune & Approve Policy<br/>(Hard Rules H01-H10 + Soft Weights)"]
    B --> C["3. Freeze Immutable Input Snapshot<br/>(SNAP-term-id + SHA-256 input_hash)"]
    C --> D["4. Queue Optimization Job<br/>(Joint CP-SAT + ALNS / Baselines)"]
    D --> E["5. Durable Worker Solves & Validates<br/>(IndependentScheduleValidator H01-H10)"]
    E -->|FEASIBLE / OPTIMAL| F["6. Draft Schedule Version Created<br/>(Workspace Review & Manual Overrides)"]
    E -->|INFEASIBLE| G["Infeasibility Diagnostics<br/>(CP-SAT Assumption Core & Relaxations)"]
    F --> H["7. Workflow Approval & Publication<br/>Draft → InReview → Approved → Published"]
    H --> I["8. Official Exports & Faculty Portal<br/>(.xlsx / .csv + Personal Timetables)"]
    H --> J["9. Post-Publish Disruption?<br/>Minimal-Change Repair (Forced vs Ripple)"]
```

### Core Rules to Understand First

1. **Published schedules are never overwritten silently.** Every solver run and every repair creates a new **`Draft`** `schedule_version`. Even when repairing a published timetable, you inspect the exact **before/after diff** and explicitly approve the repaired version before publishing it.
2. **Snapshots guarantee reproducibility.** Before solving, SchedWeave freezes the term's offerings, faculty qualifications/availability, rooms, and approved policy into an immutable `schedule_instance` identified by `input_hash` and `policy_hash`.
3. **Every save & solver outcome is validated independently.** Even after OR-Tools finishes, `IndependentScheduleValidator` checks all hard rules (`H01`–`H10`) independently of the solver model. Manual edits in the Timetable Workspace also run through this validator atomically.
4. **Contact hours are flexible per course and per professor.** A course defines default `lecture_hours` and `lab_hours` (0–9h each), an offering defines whether weekly sessions are **split** (e.g., `1h + 1h` or `1.5h + 1.5h` on distinct days) or a **single continuous straight block** (e.g., `2h`, `3h`, `5h`, `8h`), and individual professors can override LEC/LAB hours per subject alongside their `max_consecutive_hours` limit.

---

## 1. Signing In & Global Navigation

1. Open **`http://localhost:5173`**.
2. Sign in using one of the seeded institutional accounts (password: `SchedWeave!2026`):
   - **Administrator (`admin@prmsu.edu.ph`)** — full access to all 13 pages (recommended for this walkthrough).
   - **Coordinator (`coordinator@prmsu.edu.ph`)** — department/program prep, generation, repair, review submission.
   - **Faculty (`msantos@prmsu.edu.ph`)** — directed straight to the **Faculty portal**.
   - **Researcher (`researcher@prmsu.edu.ph`)** — directed to **Dashboard**, **Analytics**, and **Benchmark lab**.
3. **Topbar controls (available on every authenticated page):**
   - **Term Switcher (top-left):** Click the active term label (e.g., `AY 2026-2027 · 1st Semester`) to switch term context. Changing this attaches the `X-Term-Id` header so all views reflect the selected term.
   - **Global Search (`Ctrl+K` or 🔍):** Searches across encrypted PostgreSQL records (courses, programs, sections, faculty, rooms, terms) and jumps straight to the corresponding page.
   - **Notifications (🔔):** Displays unread schedule notifications; clicking an item marks it read.
   - **Sign Out:** Clears session storage (`schedweave.auth.token` and `schedweave.selected.termId`) and returns to login.

---

## 2. Dashboard (Overview & Readiness)

**Page:** `Overview → Dashboard`

Use the Dashboard as your morning control tower:
- **Top KPI Cards:** Placed events vs. unassigned count, faculty coverage, active rooms / closures, and hard conflicts.
- **Publication Readiness Checklist:** Tracks the 5 readiness gates before publishing (data completeness, policy approval, solver validation, departmental sign-offs, etc.) with a direct button to open the **Timetable workspace**.
- **Active Solver Job:** Shows the latest solver run status, algorithm, and validation badge.
- **Recent Activity & Attention Needed:** Shows recent hash-chained audit events and clickable alerts (e.g., pending faculty change requests or room closures) that jump to the relevant page.
- **Export summary button (top-right):** Downloads the official `.xlsx` workbook for the active schedule version.

---

## 3. Academic Setup Workflow (Pages 2–6)

Before generating a new timetable from scratch, work top-to-bottom through the **Academic setup** section in the sidebar.

### 3.1 Academic Terms (`Academic setup → Academic terms`)

1. Select an existing term from the left list (e.g., `AY 2026-2027 · 1st Semester`) or click **Create term** to define a new semester.
2. Click **Edit** on the right-hand **Term configuration** card to adjust:
   - **Semester** and **Timezone** (`Asia/Manila` default).
   - **Teaching begins / ends** dates.
   - **Slot granularity (minutes)** (default `30` minutes — enables 1h, 1.5h, 2h, ..., up to 9h continuous blocks).
   - **Campus hours** (e.g., `08:00 – 17:00`).
   - **Teaching days & windows** pill toggles (`Mon`–`Sat`).
3. Click **Save changes**. SchedWeave recalculates `total_teaching_slots` and updates the encrypted `terms` and `academic_days` rows.

### 3.2 Programs, Courses, Sections & Offerings (`Academic setup → Programs & courses`)

The Catalog page has four tabs: **Programs**, **Courses**, **Sections**, and **Offerings**. Use the toolbar's search bar and program dropdown (`All programs`, `BSIT`, `BSCS`, `BSA`) to filter any tab.

#### Managing Courses & Contact Hours
1. Switch to the **Courses** tab.
2. Click **Add Course** (top-right) to create a course with `Code`, `Course title`, `Department`, `Program`, `Units`, `Lecture / Lab hours (0–9 each)`, and `Required room type` (`Computer Laboratory`, `Lecture Room`, `Flexible Space`).
3. To edit an existing course's default hours, click its edit action to open **Edit \<Code\>**, tune **Lecture hours (LEC)** and **Laboratory hours (LAB)** (in 0.5h increments), and click **Save hours**.

#### Configuring Split Sessions vs. Straight Blocks on Offerings
1. Switch to the **Offerings** tab. An offering links a `Course` + `Section` for the active term.
2. Click **Add Offering** or edit an existing offering to open **Session format**:
   - **One-click presets:**
     - `1h + 1h split` (`2 × 60m` across 2 distinct days, same professor)
     - `Full 2h block` (`1 × 120m`)
     - `1.5h + 1.5h split` (`2 × 90m` across 2 distinct days, same professor)
     - `Full 3h block` (`1 × 180m`)
     - `Full 5h block` (`1 × 300m`)
     - `Full 8h block` (`1 × 480m`)
   - Or manually set **Modality** (`Onsite`, `Hybrid`, `Online`), **Meeting kind** (`Combined`, `Lecture`, `Laboratory`), **Sessions per week**, and **Minutes per session (30–540)**.

#### Bulk Importing Courses via Excel / CSV
1. Click **Import XLSX / CSV** (top-right) and pick a `.xlsx` or `.csv` file with columns such as `code`, `title`, `units`, `lecture_hours`, `lab_hours`, and `required_room_type`.
2. SchedWeave runs a **dry-run preview** (`POST /api/v1/imports/preview`) showing valid rows, row-level errors, and the file's SHA-256 digest without touching the catalog yet.
3. Click **Commit N rows** to atomically insert all valid new courses.

### 3.3 Faculty Management (`Academic setup → Faculty`)

1. Select a faculty member from the left roster (or click **Add faculty** to create one).
2. **Availability Grid:** Click cells on the `Mon–Fri × 08:00–16:00` grid to toggle open/preferred slots (`Available` vs. `Unavailable` / `No preference`), then click **Save availability**.
3. **Qualified Courses:** Expand/toggle **Qualified courses** to update the `H06` course–faculty eligibility matrix.
4. **Per-Professor LEC/LAB Hours & Max Straight Hours:**
   - Set the professor's **Max consecutive straight hours** (e.g., `6h` or `9h`).
   - Override `Lecture hours` and `Lab hours` for any qualified course if that specific instructor teaches a different hour split than the course default (e.g., `1L + 7Lab = 8h` straight for one professor, `2L + 2Lab = 4h` for another). Click **Save** on the course-hours panel to persist.
5. **Faculty Change Requests Queue:** At the bottom of the Faculty page, review incoming change requests submitted by faculty members from the Faculty Portal and click **Approve** or **Reject**.

### 3.4 Rooms & Closures (`Academic setup → Rooms`)

1. Review room capacity, building, features, utilization percentage, and demand status (`Available`, `High demand`, `Maintenance closure`).
2. Click **Add room** to register a new `Computer Laboratory`, `Lecture Room`, or `Flexible Space`.
3. Click **Record closure** (or the closure button on a room row) to log a `Maintenance`, `Closure`, or `InstitutionalEvent` window. This immediately informs readiness checks and solver constraints (`H08`).

### 3.5 Constraints & Policies (`Academic setup → Constraints`)

1. Inspect the active policy snapshot (e.g., `POL-2026-1.4 · Approved`) and its SHA-256 `policy_hash`.
2. **Hard Constraints (`H01`–`H10`):** Locked on by default so invalid schedules cannot be produced.
3. **Soft Constraints (`S02`, `S04`, `S05`, etc.):** Adjust the weight sliders (`0–1000`) to prioritize faculty preferences, reduce idle gaps (>90 min), or minimize building switches.
4. Click **Save new version** to mint a new immutable `Draft` policy snapshot, then click **Approve snapshot** to mark it `Approved` for upcoming solver runs.

---

## 4. Generating & Publishing a Schedule

### 4.1 Schedule Generation Console (`Scheduling → Generation console`)

1. **Freeze an input snapshot:** Click **Freeze snapshot** first whenever you've changed terms, catalog offerings, faculty availability/hours, rooms, or approved a new policy. A new snapshot (`SNAP-...`) appears in **Frozen input snapshot**.
2. **Choose Algorithm:**
   - `Joint CP-SAT + adaptive ALNS` *(recommended production & Condition D mode)* — finds an initial joint solution with OR-Tools CP-SAT, then iteratively improves soft penalties with Adaptive ALNS.
   - `Joint CP-SAT only` — pure joint constraint optimization without ALNS post-improvement.
   - `Phased CP-SAT baseline` — sequential time/room first, faculty second (research baseline).
   - `Plain genetic algorithm` — constraint-aware GA baseline (research baseline).
3. Set **Time budget (seconds)** (`10–900`), **Random seed**, and optional checkboxes:
   - **Use previous schedule as solution hint:** Warm-starts CP-SAT using the latest baseline placements.
   - **Allow partial diagnostic schedule:** Allows leaving unplaceable classes unassigned for inspection (marked partial; blocked from normal publication).
4. Click **Run schedule generation**.
5. Watch the **Solver monitor** on the right:
   - Status transitions `QUEUED` → `RUNNING` → `FEASIBLE` / `OPTIMAL` (or `INFEASIBLE` / `UNKNOWN` / `CANCELLED`).
   - Live checkpoint bars and log lines stream every second as the worker records `run_metrics`.
   - You can click **Cancel** at any time; the worker halts safely between checkpoints without touching any existing published timetable.
   - On `FEASIBLE` or `OPTIMAL`, a new **`Draft`** schedule version is automatically created and ready in the Timetable Workspace.

### 4.2 Interactive Timetable Workspace (`Scheduling → Timetable workspace`)

1. **Inspect the Timetable:**
   - Classes appear on the `Monday–Friday` × `08:00–16:00` grid.
   - Concurrent classes (different sections or rooms at the same hour) stack cleanly inside the cell without overlapping each other.
   - Each card displays `Course Code`, `Pinned` tag (if pinned), `Start–End time`, `Title`, `Section · Room`, `Faculty · Duration` (showing either `Session i/N` for split classes or `xL/yLab` breakdown).
   - Use the **Section filter** dropdown (`All sections` or a specific section like `BSIT 3A`) to focus on one cohort.
2. **Switch Versions:** Click **Version history (N)** to inspect any historical `Draft`, `InReview`, `Approved`, or `Published` version.
3. **Apply a Manual Override:**
   - Click any class card to open **Edit scheduled event**.
   - Change **Day**, **Start time**, **Room**, **Faculty**, enter an **Audit reason**, and optionally check **Pin this manual edit** (locking it for future solves).
   - Click **Commit change**. The backend checks:
     - Optimistic revision lock (prevents overwriting someone else's concurrent edit).
     - Interval overlap checks (`H02` room, `H03` faculty, `H04` section).
     - Full `IndependentScheduleValidator` (`H01`–`H10`, including capacity, room type, faculty qualification/load, and teaching windows).
   - If a rule is violated, the edit is rejected with the exact rule ID and conflict explanation.
4. **Advance Workflow & Publish:**
   - Click the primary workflow button in the top-right as the schedule progresses:
     - `Submit for review` (`Draft` → `InReview`)
     - `Approve schedule` (`InReview` → `Approved`)
     - `Publish official` (`Approved` → `Published`, Administrator only — updates the term's official published schedule and makes it visible in the Faculty Portal).
5. **Export:** Click **Export XLSX** to download the sanitized official Excel workbook (`schedweave-v<id>.xlsx`).

---

## 5. Handling Disruptions & Infeasibility

### 5.1 Minimal-Change Repair Center (`Scheduling → Repair center`)

Use this 4-step wizard whenever a real-world disruption hits a published/baseline timetable:

1. **Step 1 — Declare disruption:**
   - Pick **Disruption type**: `Room unavailable / closure`, `Faculty unavailable`, or `Day / slot blocked`.
   - Select the affected room, faculty member, or weekday, enter a reason, and click **Compute impact & continue**.
   - The **Impact preview** card immediately shows how many baseline events, faculty, sections, and rooms are impacted.
2. **Step 2 — Set protection scope:**
   - Configure **Maximum moved events** (`max_moved_events`), whether to **Freeze unaffected classes** when possible, and **Escalating radius** search.
   - Click **Run minimal-change repair**.
3. **Step 3 — Review repair diff:**
   - Inspect the exact **Before → After** diff table:
     - **Forced** moves (classes directly displaced by the disruption).
     - **Ripple** moves (minimal secondary moves required to preserve zero hard conflicts).
     - Count of **Preserved** untouched classes.
   - Click **Discard** to abort without affecting anything, or **Approve repair** to approve the newly created repaired version and mark the disruption `Repaired`.
4. **Step 4 — Approve:** Confirms the repaired candidate version is approved and ready to publish in the Timetable Workspace.

### 5.2 Infeasibility Explanation (`Scheduling → Infeasibility`)

If a solve returns `INFEASIBLE` (or you want to pre-check your data before running a full solve):

1. Click **Run live precheck** (top-right).
2. SchedWeave runs structural pre-solve sanity checks plus OR-Tools CP-SAT assumption-core extraction (`AddAssumptions` / `SufficientAssumptionsForInfeasibility`).
3. Review:
   - **Banner status:**
     - `PROVEN_INFEASIBLE` — mathematically proven conflict core (`Confidence: Proven`).
     - `UNKNOWN_TIME_LIMIT` — solver budget hit before proof (`Confidence: Time-limited` — never mislabeled as proven impossible).
     - `PRECHECK_FAILED` — model verified feasible or pre-check capacity items flagged.
   - **Conflicting constraint groups:** Expand any rule group (`H05`, `H06`, `H07`, `H08`) to see the plain-language explanation and affected count.
   - **Candidate relaxations:** Actionable remediation suggestions (e.g., adding lab slots, adjusting load caps, or opening rooms).
   - **Export report:** Downloads the full diagnostic payload as JSON.

---

## 6. Analytics, Research Benchmarks & Faculty Portal

### 6.1 Analytics & Visualization (`Insights → Analytics`)

Select any schedule version in the top-right dropdown to inspect:
- **Metrics summary:** Placement coverage, unassigned count, hard conflicts, soft penalty total.
- **Faculty workload distribution:** Assigned units vs. max units per instructor, mean, MAD, and Gini fairness metrics.
- **Room utilization heatmap:** Day × time slot occupancy density across campus rooms.
- **Objective trace:** Convergence curve of candidate vs. global-best objective across solver checkpoints.

### 6.2 Algorithm Benchmarking Laboratory (`Insights → Benchmark lab`)

Built for controlled thesis experiments (accessible to **Administrator**, **Coordinator**, and **Researcher**):

1. Configure **Repetitions (paired seeds)** (`1–10` in the worker), **Time budget (seconds)**, and **Base seed**.
2. Click **New experiment** to enqueue a paired-seed comparison across:
   - `joint_cpsat_alns` (Proposed condition D)
   - `joint_cpsat` (Joint CP-SAT only)
   - `phased_cpsat` (Phased baseline)
   - `plain_ga` (Plain GA baseline)
3. Watch live progress as the durable worker runs each `(algorithm, seed)` pair on the exact same frozen snapshot (`SNAP-...`) and policy.
4. Inspect the comparison table (Feasibility rate, Median penalty, Median runtime, Hard conflicts) and the **Reproducibility** card (`Input hash`, `Policy hash`, `Model version`, `Compute profile`, `Code commit`).
5. Click **Export CSV** in the Reproducibility card to download raw per-run results (`schedweave-experiment-<id>.csv`) for thesis tables and statistical tests.

### 6.3 Faculty Self-Service Portal (`Insights → Faculty portal`)

Sign in as **`msantos@prmsu.edu.ph`** (password `SchedWeave!2026`) to experience the Faculty view:
1. **My schedule:** View your personal week timetable, assigned load vs. fair-share cohort average, and preference satisfaction score.
2. **Preferences:** Select a brush (`Preferred`, `Available`, `Avoid`, `Unavailable`), click slots on the weekly grid, add optional comments, and save. *(Hard `Unavailable` slots are stored and enforced separately from soft `Preferred`/`Avoid` weights.)*
3. **Change requests:** Click **New request**, choose a request type, optionally enter a course code, explain the reason, and submit. The encrypted request immediately appears in the Administrator/Coordinator's **Faculty** page review queue.
