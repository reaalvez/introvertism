# SchedWeave — Unified Product Requirements Document

**A Hybrid Joint-Model CP-SAT and Adaptive Large Neighborhood Search System for Automated Class and Faculty Scheduling with Minimal-Change Repair at PRMSU Sta. Cruz**

| Document control | Value |
|---|---|
| Version | 2.1 — standalone draft |
| Date | November 27, 2026 |
| Client | PRMSU Sta. Cruz Campus |
| Owner / sponsor | Research team; campus process owner to confirm |
| Status | Proposed for adviser and beneficiary review |
| Stack | React, FastAPI, OR-Tools, PostgreSQL |
| Inputs | ChatGPT PRD v1.0; Claude PRD v0.1 |

**Reading guide:** All campus-specific policies, data volumes, performance thresholds and research targets remain provisional until approved. This specification does not establish code reuse rights or proven research novelty.

## 1. Executive summary

SchedWeave is a research-oriented web application that generates, improves, explains, and repairs semester class schedules for PRMSU Sta. Cruz. Its central innovation is a joint constraint programming model that decides when a class meets, where it meets, and which qualified faculty member teaches it, under one consistent set of constraints. Adaptive Large Neighborhood Search (ALNS) refines feasible schedules, while minimal-change repair preserves stability after disruptions. It provides institutional controls, faculty preference intake, auditability, published timetables, and export workflows.

The project addresses joint class, room, time and faculty scheduling. Its scientific claims must be tested against an accurately reproduced phased CP-SAT baseline, a plain genetic algorithm, and the institution’s recorded manual schedules. No improvement is asserted before evaluation.

## 2. Algorithmic context and proposed research contribution

| Approach | Evaluation focus |
| --- | --- |
| Sequential phased CP-SAT | Determine time and room placements before assigning faculty; evaluate the consequences of fixed earlier decisions. |
| Plain genetic algorithm | Evaluate schedule quality and feasibility using a documented encoding and repair operator. |
| Joint CP-SAT | Optimize time, room and faculty simultaneously under common constraints. |
| Joint CP-SAT with adaptive ALNS | Evaluate the additional benefit of adaptive neighborhood improvement. |
| Minimal-change repair | Compare disruption recovery against full regeneration under identical constraints. |

These are proposed experimental conditions, not claims about named existing systems. Establish research novelty through a formal literature review and controlled evaluation. Standard optimization techniques are not individually claimed as novel.

## 3. Problem definition and discovery assumptions

Hypothesis to validate: Scheduling is manual or spreadsheet-heavy; late faculty/room changes cause rework; staged scheduling may create preventable teacher assignment failures. Existing calendar creation time, conflict incidence, and campus policy are UNKNOWN until interviews and document sampling.

| Key question | Evidence required | Owner |
| --- | --- | --- |
| Who owns the authoritative schedule? | Signed process map and sign-off authority | Campus sponsor |
| What schedules are actually produced? | Past two or more semesters: class, room, faculty, section timetables | Registrar / coordinators |
| What rules are immutable? | Written contact-hour, load, day/time, room, and approval policies | Academic administration |
| What are the scale bounds? | Courses, offerings, meetings, faculty, rooms, sections, typical concurrent jobs | Scheduling office |
| What constitutes acceptable changes? | Protected classes, notice periods, approval levels, blackout periods | Faculty / administrators |
| What data may be processed? | Data inventory, consent/notice basis, retention and security requirements | Campus privacy officer |

## 4. Outcomes, goals, and exclusions

### 4.1 Product goals

Generate a valid schedule for every fully schedulable offering under declared hard constraints.

Assign a qualified faculty member and a suitable room jointly with time slots where resources permit.

Lower soft-constraint penalties and reduce unassigned offerings under equivalent input and policy conditions.

Repair disruptions without moving unaffected classes unless necessary; show the exact change set.

Distinguish feasible, proven infeasible, time-limited unknown, and invalid model statuses.

Support transparent review, administrative overrides, versioning, publishing, and Excel export.

Enable controlled algorithm-comparison experiments with repeatable inputs and recorded compute budgets.

### 4.2 Non-goals / out of scope for v1

Student-by-student enrollment optimization, examination scheduling, payroll, HR evaluation, and student grade management.

Automatic override of university policy or faculty contracts; all policy parameters require campus approval.

Guaranteeing mathematical optimality within every time budget.

Claiming machine learning unless a tested online/adaptive neighborhood-selection method is implemented and evaluated.

Cross-campus scheduling, ERP integration, and mobile-native apps at launch.

## 5. Stakeholders, personas, governance

| Role | Access / core job | Approval scope |
| --- | --- | --- |
| Campus scheduling administrator | Set policy, manage masters, run optimization, validate, publish | Publish; emergency exceptions if delegated |
| Registrar / scheduling office | Verify course offerings, final official exports and historical versions | Final records approval (TBD) |
| Department/program coordinator | Review program-specific timetable, submit preferences, request change | Departmental review |
| Faculty | Submit availability and ranked preferences; view own schedule | Own preferences, no unilateral publish |
| Student | Read published section timetable without sensitive faculty metadata | Read only |
| Researcher/evaluator | Run approved experiments on de-identified snapshots | No production publish |
| System administrator | Identity, backup, jobs, monitoring, incident response | No academic-policy exception without approval |

## 6. Scope and prioritized delivery

| Priority | Capability | Release |
| --- | --- | --- |
| P0 | Identity/RBAC, terms and master data, data validation, joint CP-SAT, infeasible/unknown status, pre-publication conflict checker, schedule grid, save/version/publish, Excel export, immutable audit | MVP |
| P1 | Faculty preferences, weighted soft constraints, minimal-change repair, change diff & approvals, baseline experiment runner | Research MVP |
| P1 | ALNS with ≥3 operators, adaptive selector, objective traces, experiment metrics, explanation module | Research MVP |
| P2 | ICS/PDF export, room utilization and fairness dashboards, notification emails, advanced filters | Post-MVP |
| P3 | Integration with institutional SIS, automated enrollment demand forecasts, multi-campus | Future |

**Release interpretation:** P0 in the original platform matrix means foundation MVP; P1 research capabilities are mandatory for thesis completion, not optional. In the detailed catalog below, P0 means thesis-release required, P1 means desirable enhancement, and P2 means deferred. If priorities differ, the thesis-release definition governs.

## 7. Functional requirements

| ID | Feature | Requirement | Acceptance | Priority |
| --- | --- | --- | --- | --- |
| FR-01 | Identity and roles | Sign in; RBAC by role/scope; authenticated write endpoints; deny cross-department leakage. | Unauthorized API calls return 403; all publish actions audited. | P0 |
| FR-02 | Academic calendar | Term, semester, weekdays, holidays, slot granularity (configurable), allowed teaching windows and breaks. | Every instance stores timezone Asia/Manila and a validated slot grid. | P0 |
| FR-03 | Course/section intake | CRUD offerings, lecture/lab meetings, durations, section cohorts, merged/cross-listed groups, modalities, capacities. | Invalid hours, duplicate identifiers and missing linkages rejected before solving. | P0 |
| FR-04 | Faculty and eligibility | Teaching qualifications, employment type, current loads, sanctioned deloading, availability, course proficiency. | Assignments exclude ineligible faculty unless explicit override policy allows, with reason. | P0 |
| FR-05 | Room inventory | Availability, capacity, features, lab/lecture type, closures, shared facilities. | Every assigned event meets room constraints; unavailable room cannot be allocated. | P0 |
| FR-06 | Rule configuration | Hard/soft policy version with scope and effective date, approval, values, and validation. | Every run persists exact immutable policy snapshot. | P0 |
| FR-07 | Import/export | Preview Excel/CSV, field mapping, dry-run validation, row-level errors, atomic commit; workbook export. | No partial bad import; output matches published version and includes metadata. | P0 |
| FR-08 | Joint schedule generation | All class time, room, and faculty variables optimized in coordinated CP-SAT model. | No room/faculty/section hard conflicts in independently checked feasible result. | P0 |
| FR-09 | Job lifecycle | Queued/running/feasible/optimal/infeasible/unknown/failed/cancelled with progress and audit. | Refresh/restart does not erase jobs; cancellation is safe; idempotency key supported. | P0 |
| FR-10 | Timetable & review | Filter by program/year/section/faculty/room/day; show warnings and unassigned classes. | All displayed entries trace to saved solution version. | P0 |
| FR-11 | Manual overrides | Drag/edit assignment; validate immediately; lock as hard or suggest as preference; record author and reason. | Invalid hard change blocked unless documented approved exception scenario. | P0 |
| FR-12 | Version and publication | Draft → Review → Approved → Published → Superseded; compare, rollback draft, publish atomically. | Published version immutable and stable under concurrent approvals. | P0 |
| FR-13 | Preference portal | Ranked days/times, unavailable slots, optional comments and expiry; show submission status. | Hard unavailability and soft preferences differentiated explicitly. | P1 |
| FR-14 | Minimal-change repair | Disruption intake; preserve unaffected schedule; repair with multi-event neighborhood and bounded changes. | Change count, affected users, reasons and hard validation displayed before approval. | P1 |
| FR-15 | Adaptive improvement | ALNS destroy/repair operators with scored adaptive selection; incumbent safeguards. | Best-known feasible schedule never replaced by objectively worse candidate. | P1 |
| FR-16 | Infeasibility explanation | Explain confirmed conflicting rule groups, data defects, and actionable candidate relaxations. | No unproved statement of impossibility; explain status and diagnostic confidence. | P1 |
| FR-17 | Analytic views | Utilization, uncovered demand, workload dispersion, conflict breakdown, objective and run timelines. | Numbers reconcile to version and exported metrics. | P1 |
| FR-18 | Experiment runner | Benchmark algorithms with shared instance, seed, policy, stopping rules and exports. | Persist raw outcomes, hardware, versions, validation, paired run IDs. | P1 |
| FR-19 | Notifications | Notify only impacted faculty/coordinators after approved publication and change. | No notification for discarded drafts; retries do not duplicate sends. | P2 |

### Detailed thesis-release requirement catalog

The FR-01–FR-19 rows above are umbrella capabilities; the following IDs are implementation-level requirements. The umbrella acceptance criteria apply to all corresponding detailed requirements. No exception may bypass an unrelaxable hard rule.

Priority: **P0** = must for thesis demo, **P1** = should, **P2** = nice to have.

### 7.1 Authentication and Roles
| ID | Requirement | Pri |
|---|---|---|
| FR-AUTH-1 | Role-based access: Admin, Department Head/Coordinator, Faculty (and optional read-only Viewer). | P0 |
| FR-AUTH-2 | Secure login with hashed passwords and session/JWT expiry. | P0 |
| FR-AUTH-3 | Department-scoped permissions (heads see only their program/department data). | P1 |
| FR-AUTH-4 | Audit log of who changed what and when. | P0 |

### 7.2 Master Data Management
| ID | Requirement | Pri |
|---|---|---|
| FR-DATA-1 | CRUD for academic term, programs, year levels, sections, courses (lecture/lab hours, required room type). | P0 |
| FR-DATA-2 | CRUD for rooms (capacity, type, building, availability windows). | P0 |
| FR-DATA-3 | CRUD for faculty (department, max load, employment type, qualified courses, availability). | P0 |
| FR-DATA-4 | Configurable time grid (days, slot length, breaks, campus hours). | P0 |
| FR-DATA-5 | Bulk import from Excel/CSV with validation report (row-level errors). | P0 |
| FR-DATA-6 | Course–faculty qualification matrix. | P0 |
| FR-DATA-7 | Pre-assigned ("pinned") classes and blocked slots/rooms. | P0 |

### 7.3 Constraint Configuration
| ID | Requirement | Pri |
|---|---|---|
| FR-CON-1 | Hard constraints enabled by default and non-removable unless flagged as relaxable (see §6). | P0 |
| FR-CON-2 | Soft constraints with admin-adjustable weights, with presets. | P0 |
| FR-CON-3 | Constraint groups carry human-readable names used by the explanation engine. | P0 |
| FR-CON-4 | Save/load constraint profiles per term. | P1 |

### 7.4 Schedule Generation (Joint Model)
| ID | Requirement | Pri |
|---|---|---|
| FR-GEN-1 | Generate a full timetable assigning every class meeting a day/time, room, and faculty in **one** solve. | P0 |
| FR-GEN-2 | Run asynchronously as a job with progress, time limit, and cancel. | P0 |
| FR-GEN-3 | Return validated incumbent when available plus applicable bound/gap/status (OPTIMAL, FEASIBLE, INFEASIBLE, UNKNOWN). | P0 |
| FR-GEN-4 | Accept previous schedule as a **solution hint** for warm starts. | P0 |
| FR-GEN-5 | Report unassigned classes explicitly if the admin allows partial schedules. | P0 |
| FR-GEN-6 | Persist solver parameters, seed, and model version for reproducibility. | P0 |

### 7.5 ALNS Improvement
| ID | Requirement | Pri |
|---|---|---|
| FR-ALNS-1 | After an initial feasible solution, iteratively destroy a neighborhood and re-optimize it with CP-SAT while fixing the rest. | P0 |
| FR-ALNS-2 | Provide multiple destroy operators (e.g., worst-penalty classes, one faculty's load, one room's day, one section, random, time-window). | P0 |
| FR-ALNS-3 | Adaptive operator selection: weights updated by observed improvement (roulette-wheel or bandit). | P0 |
| FR-ALNS-4 | Acceptance criterion configurable (improving-only, simulated-annealing style). | P1 |
| FR-ALNS-5 | Stop conditions: time budget, iterations, or no-improvement window. | P0 |
| FR-ALNS-6 | Log per-iteration operator, neighborhood size, delta objective, and acceptance for analysis. | P0 |

### 7.6 Minimal-Change Repair
| ID | Requirement | Pri |
|---|---|---|
| FR-REP-1 | Admin can declare a disruption: faculty unavailable/withdrawn, room unavailable, slot blocked, section added/removed, class cancelled. | P0 |
| FR-REP-2 | System computes a repaired schedule minimizing the number of changed classes (time, room, or faculty change) subject to hard constraints. | P0 |
| FR-REP-3 | Lexicographic or weighted objective: (1) feasibility, (2) minimal moves, (3) soft-penalty quality. | P0 |
| FR-REP-4 | Show a **diff view**: before/after for each changed class, with reason. | P0 |
| FR-REP-5 | Allow "freeze" of classes the admin does not want touched. | P1 |
| FR-REP-6 | Escalating radius: try repairing within the disrupted neighborhood first, widen only if needed. | P1 |
| FR-REP-7 | Admin must approve the repair before it is published. | P0 |

### 7.7 Explainable Infeasibility
| ID | Requirement | Pri |
|---|---|---|
| FR-DIAG-1 | On INFEASIBLE, identify a sufficient, optionally reduced set of colliding constraint groups using assumption literals / core extraction. | P0 |
| FR-DIAG-2 | Present the conflict in plain language, e.g., "Lab rooms are overbooked on Mon–Wed for BSIT 2 (needs 14 lab-hours, 12 available)". | P0 |
| FR-DIAG-3 | Suggest relaxations ranked by estimated impact (e.g., add a lab slot, review an authorized load-cap exception). | P1 |
| FR-DIAG-4 | Offer "relax and re-solve" action with the chosen relaxation. | P1 |
| FR-DIAG-5 | Pre-solve **sanity checks**: capacity and workload arithmetic that catch obvious impossibilities before running the solver. | P0 |
| FR-DIAG-6 | For conflicts in manual overrides, state which constraint is violated and by which entity. | P0 |

### 7.8 Manual Overrides
| ID | Requirement | Pri |
|---|---|---|
| FR-MAN-1 | Drag-and-drop or form-based move of a class in the timetable grid. | P0 |
| FR-MAN-2 | Live validation: show hard-constraint violations and soft-penalty change before committing. | P0 |
| FR-MAN-3 | Option to **pin** a manual edit so later solves respect it. | P0 |
| FR-MAN-4 | Option to ask the solver to "fix around" the manual edit via minimal-change repair. | P1 |
| FR-MAN-5 | Undo/redo and version history of schedules. | P1 |

### 7.9 Faculty Portal
| ID | Requirement | Pri |
|---|---|---|
| FR-FAC-1 | Faculty submit time availability and preferences (preferred/avoid slots, days off, max consecutive hours, preferred courses) within an admin-defined window. | P0 |
| FR-FAC-2 | View personal schedule (week grid, list), mobile-responsive. | P0 |
| FR-FAC-3 | View own workload summary versus fair-share average. | P1 |
| FR-FAC-4 | Notification (in-app, optionally email) when their schedule changes. | P1 |
| FR-FAC-5 | Request a change with a reason; request routes to admin. | P2 |

### 7.10 Visualization and Analytics
| ID | Requirement | Pri |
|---|---|---|
| FR-VIZ-1 | Timetable grid by section, faculty, and room. | P0 |
| FR-VIZ-2 | Conflict heatmap (day × time, color by conflict/penalty density). | P0 |
| FR-VIZ-3 | Room utilization heatmap and utilization percentages. | P0 |
| FR-VIZ-4 | Faculty workload and fairness charts (units per faculty, deviation from mean, Gini/std-dev). | P0 |
| FR-VIZ-5 | Solver progress chart (objective vs. time, ALNS operator success rates). | P1 |
| FR-VIZ-6 | Algorithm comparison dashboard (§10 metrics across methods). | P0 |

### 7.11 Export
| ID | Requirement | Pri |
|---|---|---|
| FR-EXP-X1 | Export master timetable, per-section, per-faculty, and per-room schedules to Excel (.xlsx). | P0 |
| FR-EXP-X2 | Export conflict/diagnostic report and repair diff. | P1 |
| FR-EXP-X3 | Export benchmark results as CSV for thesis tables. | P0 |
| FR-EXP-X4 | Print-friendly / PDF view of timetables. | P2 |

### 7.12 Benchmark Harness
| ID | Requirement | Pri |
|---|---|---|
| FR-BEN-1 | Run the same instance through: (a) SchedWeave joint CP-SAT + ALNS, (b) phased baseline, (c) plain GA, and compare with (d) the current manual schedule. | P0 |
| FR-BEN-2 | Fixed seeds, time budgets, and repeated runs (target 20–30 per stochastic method; minimum 10 only with documented compute limitation) with stored results. | P0 |
| FR-BEN-3 | Disruption scenario generator for repair experiments. | P0 |
| FR-BEN-4 | Synthetic instance generator with controllable tightness for scaling tests. | P1 |

## 8. Core workflows and state transitions

### 8.1 First-time setup

Admin creates term → imports programs/courses/sections/faculty/rooms → configures availability and official workload rules → previews data quality → obtains policy approval → freezes input snapshot → queues generation → reviews result and diagnostics → resolves flagged issues → approves and publishes → exports timetable.

### 8.2 Disruption and repair

Authorized user reports room closure/faculty absence/new offering → system identifies impacted sessions and fixed/protected sessions → administrator chooses event horizon and repair scope → solver minimizes number of changed sessions subject to hard feasibility → optional ALNS refinement explores neighbors within movement budget → review screen shows before/after and stakeholder impact → owner approves → publish new version atomically. If no valid repair is found, original published schedule remains authoritative.

### 8.3 Solver run states

QUEUED → RUNNING → {FEASIBLE, OPTIMAL, INFEASIBLE, UNKNOWN, FAILED, CANCELLED}. FEASIBLE and OPTIMAL outcomes are eligible for REVIEW only after independent hard-constraint validation. UNKNOWN may carry a validated incumbent, but must not be described as proof of impossibility. Every run references input_hash, policy_hash, solver_version, seed, allocated_time_seconds, and logs.

## 9. Scheduling domain model and constraints

### 9.1 Modeling units

An Offering identifies a course-section-term combination. One or more MeetingRequirements specify weekly frequency, duration, modality, same-faculty and grouping rules. A ScheduledEvent is one meeting placement, referencing Offering, meeting template, start/day, room, faculty, and schedule version. Multiple linked section cohorts can share a single event when approved; avoid counting a merged event as a duplicate conflict.

### 9.2 Hard constraints (all configurable where policy permits)

H01: Each mandatory meeting is assigned exactly once, or explicitly marked unassigned under a documented partial-solution policy.

H02: No overlapping physical meetings in the same room; include closures and locked external bookings.

H03: No faculty has simultaneous assignments; respect documented hard unavailable hours.

H04: No section/cohort attends overlapping mandatory sessions; merged/co-taught sessions treated explicitly.

H05: Room type, capacity, equipment, accessibility and modality suit the event.

H06: Faculty meets approved eligibility, qualification, and maximum load limits, including existing commitments.

H07: Approved academic contact hours, meeting duration, permitted times, breaks, and campus operating windows.

H08: Locked classes, imposed institutional events, legal/contractual limits, and course coupling/mirror patterns.

H09: Required continuation: connected lab/lecture relationships, multi-day consistency where declared hard.

H10: Shared or co-taught events maintain a unique logical event and correct resource use.

All campus-specific scheduling patterns, workload tiers and break periods require direct institutional confirmation.

### 9.3 Soft constraints and measurable penalties

| Penalty | Definition / unit | Tunable weight |
| --- | --- | --- |
| Unassigned | Count of mandatory offerings/events left uncovered; very high priority | w_u |
| Faculty preference | Weighted disutility of assigned times vs ranked preferences | w_p |
| Fairness | MAD or normalized load variance; within comparable employment cohorts | w_f |
| Gaps | Total or max idle time over specified threshold | w_g |
| Room use | Unused capacity / excessive room switches / undesired building movement | w_r |
| Student day load | Excess hours and late-night/early-day sessions | w_s |
| Instability | Number of moved sessions; optional total displacement minutes | w_m |

Objectives require predeclared normalization and priority policy, not ad hoc weighted scores. Recommended lexicographic order: (1) minimize mandatory unassigned requirements; (2) minimize violations of relaxable institutional conditions only if authorized; (3) minimize changed sessions in repair mode; (4) minimize normalized soft penalties. Define distinct objective sets for generation and repair, and always report their components.

### 9.4 Additional policy semantics

Class meetings must occupy consecutive slots within one teaching day. Faculty preference weights distinguish unavailable from merely undesirable. Room consistency, course preference, maximum consecutive teaching hours, and spread across days are separately configurable; classify each as hard or soft only after institutional approval. A roomless online meeting uses an explicit modality-specific null room, not a missing assignment.

## 10. Algorithm specification

### 10.1 Joint CP-SAT model

For each meeting requirement e, build feasible candidate placements p = (day, start, room, faculty) after static eligibility pruning. For small/medium bounded instances, binary x[e,p] indicates selection. For larger instances, use factored integer variables and optional interval variables, with reified room/faculty participation. Model exactly-one assignment (or a high-cost unassigned sentinel), NoOverlap/AtMostOne for rooms/faculty/sections, load-cap constraints, and policy coupling. Candidate counts and memory must be benchmarked; avoid enumerating the Cartesian product if too large.

CP-SAT uses integer variables and scaled integer coefficients, with checked bounds/overflow. Static preprocessing eliminates impossible rooms, unavailable faculty, and illegal time slots. Variable symmetry breaking must preserve all valid optima and be tested on tiny exhaustively enumerated instances. Feed previous valid assignments as hints; hints do not guarantee feasibility or improvement.

### 10.2 Initial optimization and stopping

Solve for first feasible schedule under a fixed time budget, then optimize primary and secondary objectives. Record model size, feasible bound, best objective, relative gap if meaningful, status and termination reason. If stage 1 is feasible but not proven optimal, avoid calling later lexicographic stages exact unless a justified bound/fix is used. Make run seeds, worker counts, hardware and time limits explicit.

### 10.3 ALNS research component

Start from validated feasible incumbent. On each iteration: select a destroy operator using learned performance scores; select a neighborhood repair operator; free a chosen subset of event decisions; rebuild a CP-SAT submodel with untouched decisions fixed; accept an eligible candidate according to a documented acceptance scheme; update operator scores; record incumbent and improvement trace. Reject any hard-invalid candidate. Maintain a separate immutable best incumbent.

| Operator | Selection rule | Purpose |
| --- | --- | --- |
| Conflict-pressure destroy | Select high soft-penalty sessions and their collision neighborhood | Improve concentrated penalties |
| Faculty overload / fairness destroy | Release sessions for most imbalanced faculty and eligible swaps | Improve load equity |
| Room bottleneck destroy | Release sessions in highly utilized compatible-room cluster | Recover scheduling flexibility |
| Temporal block destroy | Select affected days/times plus adjacent meetings | Reduce gaps / recover availability |
| Random diversification | Seeded stratified random neighborhood | Escape stagnation |
| Disruption-anchored destroy | Affected events + dependency graph radius 1..k | Local minimal-change repair |

Adaptive selector: sliding-window reward for verified improvement per second, plus a bounded exploration mechanism (e.g., exponential weight update or UCB1 bandit). ALNS is adaptive search; it does not automatically qualify as predictive ML. If claiming a learning system, define a state/action/reward representation, learning update, ablation against fixed/random selection, and saved policy traces.

### 10.3.1 Reference adaptive controller (proposed default)

Initialize each operator weight to 1. Select operator i with probability w_i / sum(w). Maintain a positive floor of 0.1. Every 20 iterations update w_i = max(0.1, 0.8 w_i + 0.2 mean_reward_i) for operators used; unused weights remain unchanged. Reward 5 for a new global best, 3 for improving current, 1 for accepted non-improvement, 0 for rejection or timeout without a candidate. Default acceptance is improving-only; simulated annealing is an experimental alternative, never a license to violate hard constraints. Start with 10% of movable meetings (minimum one); adjust within 5–40% after stagnation or subproblem timeouts. All numbers are provisional tuning parameters, frozen before held-out experiments. Use one shared deadline including model construction and validation. Log operator, weight, neighborhood size, seed, status, elapsed time, candidate/current/best objectives and reward.

### 10.4 Minimal-change repair objective

Let b_e be the published baseline placement of event e, and y_e = 1 iff its faculty, room, day, or start time changes (with separate dimensions for optional reporting). For mandatory changed events, enforce y_e ≥ indicator(new assignment differs from b_e). Minimize first the number of moved previously published events, then movement distance, stakeholder disruption, and soft penalty. Forced changes count separately from discretionary ripple effects. Protect fixed events explicitly. Optional repair budgets bound moved events and affected faculty; declare infeasible or unknown when the bound cannot be met.

Repair expansion is a heuristic, not proof of globally minimal movement. Expand from directly affected meetings to shared faculty, section, room and temporal dependencies, then optionally the full movable set. A feasible local repair is an incumbent; continue widening or run a global bound/proof check within budget if claiming minimum. For added/cancelled meetings report additions/removals separately from changes to surviving stable meeting IDs. Use the same repair objective across neighborhoods.

### 10.5 Explainable infeasibility and status correctness

Use cheap prechecks (no qualified faculty, insufficient room-hour capacity, contradictory locks, missing duration) before solver. For conflicting hard-rule groups, build a separate diagnostic model with controlled enforcement assumption literals only for compatible guardable constraints; query sufficient assumption core when solver proves infeasible. Core is a sufficient subset and is not necessarily minimal or unique. Optionally shrink cores by reruns with a hard timeout and find suggested minimum-cost relaxations in an auxiliary model. For global constraints that are not safely guardable, use documented capacity bounds and isolated feasibility probes; never claim a complete explanation.

Status messages: INFEASIBLE = mathematically proven under the exact model; UNKNOWN = no proof under budget; MODEL_INVALID = malformed formulation; FEASIBLE = valid incumbent without optimality proof; OPTIMAL = solver-certified objective optimum. Administrative advice is explicitly labeled a candidate relaxation and requires institutional review.

## 11. Technical architecture

Recommended modular monolith plus separate bounded solver worker processes. React SPA calls FastAPI REST. FastAPI validates requests and persists PostgreSQL domain entities and immutable instance snapshots. Job queue hands snapshot IDs to worker; workers construct CP-SAT models, optionally run ALNS, persist metrics/solution versions, and publish progress. Do NOT use an in-memory global schedule as the source of truth; concurrent workers require shared durable state. Use server-side durable state and leases to recover after restarts.

| Component | Technology | Responsibility |
| --- | --- | --- |
| Browser | React + Vite + TypeScript suggested | Timetables, imports, reviews, portals, analytics |
| API | Python FastAPI + Pydantic | Authentication integration, policy enforcement, validation, query & commands |
| Solver worker | Python + OR-Tools CP-SAT | Joint model, ALNS, repair, diagnostics |
| Database | PostgreSQL + Alembic | Canonical entities, versions, runs, audit, published state |
| Queue | PostgreSQL-backed queue initially; Redis/RQ/Celery optional | Durable work dispatch, cancellation and retries |
| Files | Private object storage / managed bucket | Import provenance, export artifacts, anonymized test datasets |
| Telemetry | Structured JSON logs + metrics | Run lifecycle, objective trace, errors, performance |
| Deployment | Managed HTTPS services with worker resource limits | Secure hosting and backup |

### 11.1 Architecture and trust boundaries

Browser ↔ HTTPS FastAPI → PostgreSQL. FastAPI → durable job queue → isolated solver worker → immutable solution/run tables. Protected downloadable exports are generated from approved schedule_version IDs. Faculty endpoints enforce server-side ownership rather than relying on front-end route hiding. An atomic publication transaction switches the term’s official_version_id only when the reviewed snapshot is still current.

### 11.2 Suggested modules

identity; academic_calendar; catalog; course_offerings; resource_registry; faculty_preferences; constraints_policy; imports; solver/model_builder; solver/quality; solver/alns; solver/repair; solver/diagnostics; schedule_versions; approvals; exports; analytics; experiments; audit; notifications. Keep solver interfaces independent from FastAPI request objects and ORM models; transfer canonical validated instance DTOs.

## 12. Data model: proposed key tables

| Entity | Representative fields / key relations |
| --- | --- |
| users / role_assignments | user_id, auth_subject, status, role, department_scope |
| terms / academic_days | term_id, timezone, week_pattern, day rules, version |
| departments / programs / courses | ownership, course_code, units, contact-hour template |
| sections / cohorts | section_id, year_level, program_id, cohort_tags, expected_size |
| offerings / meeting_requirements | offering_id, course_id, section_id; duration, weekly_count, required_room_type |
| faculty / qualifications / preferences | faculty_id, status, specialization, unit rules, hard unavailability, preference rank |
| rooms / room_unavailability | room_id, capacity, type, equipment, closures |
| policies / policy_rules | policy_version_id, rule_key, severity, value, approved_by |
| schedule_instances | instance_id, term_id, normalized_input_hash, policy_version_id, snapshot_uri |
| solver_runs / run_metrics | run_id, algorithm, seed, budget, status, objective components, CPU/memory |
| schedule_versions / schedule_events | version_id, parent_version_id, state, event coordinates, assigned faculty/room |
| disruptions / repair_changes | disruption_id, baseline_version_id, affected resources; per-event before/after |
| reviews / approvals / audit_events | actor, action, timestamp, reason, outcome, old/new hashes |
| experiments / benchmark_results | dataset, algorithm config, paired seed, metrics, code commit SHA |

Enforce composite uniqueness for official section/term identifiers and versions; add exclusion or equivalent conflict guards for publish-time room/faculty/time overlap where practical. Version every policy and snapshot so research results can be reproduced.

## 13. API contract (proposed v1)

| Method / path | Function | Notes |
| --- | --- | --- |
| POST /api/v1/imports/preview | Dry-run mapping and validation | Temporary upload, row-level errors |
| POST /api/v1/imports/commit | Atomic import into draft | Idempotency key required |
| GET /api/v1/terms/{id}/instances | List frozen input snapshots | Role scoped |
| POST /api/v1/solver-runs | Submit generate/ALNS/repair run | algorithm, instance_id, config, baseline_version_id |
| GET /api/v1/solver-runs/{id} | Status, bounds, metrics | Do not expose sensitive raw diagnostics |
| POST /api/v1/solver-runs/{id}/cancel | Cancel safely | No publication side effect |
| GET /api/v1/schedules/{version_id} | Versioned timetable view | Pagination and filtering |
| POST /api/v1/schedules/{id}/overrides | Validate proposed override | Optimistic concurrency/version field |
| POST /api/v1/disruptions | Report closure/absence/change | Authorization required |
| POST /api/v1/repairs | Run minimal-change repair | baseline_id + disruption_id |
| GET /api/v1/repairs/{run_id}/diff | Before/after and movement metrics | Review view |
| POST /api/v1/schedules/{id}/submit-review | Advance workflow | Author attribution |
| POST /api/v1/schedules/{id}/approve | Approve validated schedule | Distinct approver where required |
| POST /api/v1/schedules/{id}/publish | Atomic official publication | Audit and concurrency precondition |
| GET /api/v1/exports/{version_id}.xlsx | Download official workbook | Signed short-lived URL |
| POST /api/v1/experiments | Launch benchmark job | Researcher-only; redacted output |

## 14. UI / information architecture

| Screen | Key interactions | Critical feedback |
| --- | --- | --- |
| Dashboard | Term selector, last published version, conflicts, jobs | Hard warnings and publication status |
| Data management | Courses/sections/faculty/rooms/import validators | Missing fields, duplicates and source version |
| Policy editor | Hard/soft toggle where authorized, weights, preview | Effect on feasibility, approval requirement |
| Scheduler lab | Choose algorithm, budget, seed, run and compare | Solver status, incumbent vs proof, objective components |
| Timetable viewer | Calendar/grid, filters, room/faculty/section modes | Clashes, unassigned classes, merged meetings |
| Repair workbench | Select disruption, protection rules, diff and approve | Moved class count and ripple effects |
| Diagnostics | Constraint group evidence and candidate relaxations | Proof vs heuristic diagnosis labels |
| Faculty portal | Availability, ranked preferences, own schedule | Published status, cutoff date and privacy |
| Results dashboard | Benchmark charts and downloadable raw results | Matched instances, confidence intervals and limits |
| Administration | Roles, audit logs, exports, retention policies | Change actor and timestamps |

### 14.1 Frontend shell delivery contract

Use React, Vite and TypeScript as proposed defaults. Organize by feature: auth, terms, catalog, faculty, rooms, policies, scheduling, repair, diagnostics, analytics, experiments and shared UI. Provide role-aware layouts and routes for admin, coordinator, faculty and researcher. Suggested routes: /admin/dashboard, /admin/terms, /admin/courses, /admin/sections, /admin/faculty, /admin/rooms, /admin/imports, /admin/policies, /admin/scheduler, /admin/schedules/:id, /admin/repair, /admin/diagnostics, /admin/analytics, /research/benchmarks, /faculty/preferences, /faculty/schedule. Use typed API adapters with mock fixtures, never present mock solver results as real. Each screen handles loading, empty, error, unauthorized and stale states. Timetable has keyboard-accessible form editing as alternative to drag-and-drop. Shell acceptance: navigation, role fixtures, responsive 360px faculty view, mocked generate/cancel/review/repair flows and contract tests; no real solver, authentication or persistence is claimed until integrated.

## 15. Nonfunctional requirements and target service levels

| Area | Proposed acceptance target (validate with sponsor) |
| --- | --- |
| Correctness | Zero violations of declared unrelaxable hard constraints in published schedules; independent validator required |
| Performance | Pilot-sized feasible instance: first feasible ≤5 minutes median; generation capped at configurable 15 minutes; repair ≤3 minutes median. Targets contingent on benchmark instance size and hardware. |
| Availability | ≥99% monthly for reader-facing web UI during term scheduling windows, excluding announced maintenance |
| Durability | No loss of approved/published schedule after API restart; backups with tested restoration |
| Concurrent editing | Optimistic concurrency; stale override fails with 409 and reload guidance |
| Security | TLS; least privilege; server-side RBAC; password handled by trusted auth provider; no secrets in repository |
| Privacy | Philippines Data Privacy Act compliance review, data minimization, documented retention and access logging |
| Accessibility | WCAG 2.2 AA as design target, keyboard usable timetables and non-color-only status indicators |
| Observability | 100% solver jobs have correlated audit ID, termination reason, duration and validation outcome |
| Data exports | Deterministic XLSX for identical approved version; timezone and generation metadata included |
| Scalability | Pilot benchmark on true campus instance; state memory and variables per event in report |
| Reproducibility | Immutable dataset, deterministic seed where supported, versioned dependencies and code SHA |

## 16. Measurement and research evaluation

### 16.1 Research questions and hypotheses

RQ1: Does joint CP-SAT reduce unassigned classes and improve feasible schedule quality relative to sequential phased CP-SAT under matched constraints and compute budgets?

RQ2: Does CP-SAT + adaptive ALNS improve soft-constraint objective compared with joint CP-SAT alone and with a plain genetic algorithm?

RQ3: Does lexicographic minimal-change repair reduce elective schedule movement and repair time relative to full regeneration, while maintaining feasibility?

RQ4: How useful and accurate are the system’s proof-aware diagnostic explanations for administrators?

RQ5: Is the application usable and acceptable to relevant scheduling personnel?

### 16.2 Comparison conditions and fairness

Compare four required conditions: A: present manual campus schedule (descriptive reference, not equal compute-time algorithm); B: phased CP-SAT independently implemented from a documented algorithm specification and constrained to same PRMSU rules; C: plain genetic algorithm with constraint-aware encoding and repair; D: proposed joint CP-SAT + ALNS. Add necessary ablations E: joint CP-SAT only, F: joint CP-SAT + fixed/random LNS, G: joint CP-SAT + adaptive ALNS without/with repair objective. Benchmark exactly the same inputs, eligibility, hard rules, objective definitions, worker hardware and clock budgets wherever meaningful.

Implement the phased baseline independently using the common validated data model. Freeze baseline implementation versions and document algorithm parameters. Manual data should be reconciled to actual policy and annotated if known manual schedule contains violations.

### 16.3 Core metrics and formulas

| Metric | Operational definition | Preferred direction |
| --- | --- | --- |
| Hard conflicts | Independent checker count of simultaneous room/faculty/section overlaps + hard-rule breaches | 0 |
| Unassigned | Count and percentage of mandatory meeting requirements missing faculty, room, or valid time | Lower |
| Soft penalty | Predefined normalized, transparent weighted sum and separate objective dimensions | Lower |
| Generation runtime | Monotonic wall-clock seconds: valid inputs → certified solver end; plus time-to-first-feasible | Lower |
| Repair movement count | Count of baseline events whose published assignment tuple changes; report forced vs ripple | Lower |
| Repair time | Seconds to valid new schedule, under identical disruption and allowed scope | Lower |
| Faculty load dispersion | MAD/Gini/variance within eligible comparable groups; not raw across mixed statuses | Lower |
| Room utilization | Used compatible room-hours / available compatible room-hours; not simply maximize occupancy | Contextual |
| Feasibility rate | Number of instances yielding valid incumbent / total eligible instances under time limit | Higher |
| Infeasibility diagnosis precision | Expert-validated relevant rule groups / diagnosed groups on proven-infeasible cases | Higher |
| Explainability usefulness | Task completion and expert rubric scores; diagnostic accuracy separately | Higher |
| Usability | SUS standard 10-item score plus role-specific task success and time | Higher |

Accuracy/precision/recall/F1 are NOT the natural primary metrics for deterministic scheduling. Use them only for a labeled diagnostic classification subsystem, if one is genuinely built with expert ground truth. For the scheduling research, report feasibility, objectives, runtime, coverage, and disruption stability instead.

### 16.4 Protocol and statistical analysis

Collect ≥2 historical semesters if permission permits, plus realistic synthetic perturbations and scale variants; do not invent actual campus data. For each algorithm × instance, perform at least 20–30 seeded runs when stochastic, subject to feasibility of compute budget; record paired seeds, identical time limits, objective weights, solver versions, available CPU/RAM, and intervention counts. Report medians, IQR, 95% bootstrap confidence intervals and paired effect sizes. Use Wilcoxon signed-rank/permutation analysis when appropriate after checking pairing; adjust for multiple comparisons. Record censoring/timeouts separately. Compare repair on prespecified disruptions: faculty absent, room closed, added section, locked meeting, altered course requirement.

Assess validity with independent schedule checker; expert review of policy semantics; hold out semesters for generalization; disclose whether manual baseline contains unknown constraints. Usability: trained real schedulers and faculty with task-based UAT, separate from expert assessment of diagnostic fidelity. SUS sample interpretation must acknowledge small sample sizes.

### 16.5 Proposed provisional pass/fail thresholds

Mandatory: zero unapproved hard violations in every published candidate; all findings reproducible; status distinctions accurate. Research hypotheses: seek a statistically supported reduction in unassigned sessions and/or soft penalty at matched budget, a meaningful reduction in repair movement (proposed ≥30% median vs regeneration), and administrator-rated acceptable explanations. These are TARGETS, not promised findings; preregister thresholds before primary experiments. Usability proposed SUS ≥68 with confidence interval shown, plus ≥90% success on essential admin tasks.

### 16.6 Experiment matrix and release targets

| Experiment | Comparison | Required evidence |
|---|---|---|
| E1 | Manual, phased, GA, joint + ALNS | Coverage, hard violations, penalty, runtime; manual descriptive only |
| E2 | Pruning, intervals vs equivalent formulation, symmetry, hints, worker count | Candidate/model size, memory, time-to-feasible, final quality; equivalent feasible sets verified |
| E3 | Joint alone, uniform/fixed LNS, adaptive ALNS | Equal total budgets, operator traces, effect sizes |
| E4 | Minimal-change repair vs regeneration and GA rerun | Paired disruptions, forced/elective moves, success and runtime |
| E5 | Known injected infeasible cases and feasible controls | Core sufficiency, group precision/recall where labeled, false explanations on UNKNOWN |
| E6 | Increasing size and resource tightness | Feasibility rate, runtime, peak RAM, quality |

Proposed diagnostic target: at least 90% correct identification on predefined injected-fault cases, with denominator and multi-cause scoring specified. Repair improvement target: at least 30% median fewer moved meetings; 70% is a stretch goal, not a release guarantee. Performance targets: 5-minute median first feasible, 3-minute median repair; 30 seconds is a stretch target for single local disruptions. Full coverage is mandatory for normal publication; incomplete diagnostic schedules remain drafts unless an explicit approved exception policy permits otherwise. Report negative results rather than treating statistical superiority as a software acceptance gate. Public timetabling benchmarks may be used only for compatible subproblems or clearly documented faculty extensions.

## 17. Privacy, security, ethics, and IP

Process faculty names, employment status, preferences and availability only for a documented legitimate institutional purpose. Avoid protected demographic traits in fairness penalties.

Public/student view contains only approved published timetable fields; private availability and exception reasons remain role-restricted.

Implement secure sessions, CSRF controls if cookie auth, endpoint rate limits, input validation, output encoding, protected export links, signed access logs, backup encryption and routine dependency scanning.

Treat uploaded workbooks as untrusted; validate file size, MIME, extension, formula injection risk, dangerous formulas in output, duplicate identifiers and CSV spreadsheet injection.

Research datasets must be de-identified when transferred outside campus systems; retain a campus-approved data-use agreement and research ethics approvals as applicable.

Review licenses for any third-party code or UI assets before reuse. Public source visibility is NOT a grant of unrestricted reuse; keep original code separate unless permission/license authorizes reuse.

Explain fairness tradeoffs without using objective values to make employment decisions or represent performance quality.

## 18. Dependencies, risks and mitigation

| Risk | Likelihood / impact | Mitigation |
| --- | --- | --- |
| Campus policies differ from reference projects | High / high | Rule discovery workshops, sign-off matrix, policy versioning |
| Joint model too large for real campus | Medium / high | Domain pruning, decomposition by disconnected resource graph, conditional interval models, bounded workers |
| Faculty availability incomplete | High / high | Data quality report, missing-data defaults approved by campus, no fabricated availability |
| No feasible timetable | High / medium | Precheck + proof-aware diagnostics, controlled priority relaxations |
| ALNS no improvement over CP-SAT | Medium / high | Ablation, honest negative results, predefined budget and operator tuning |
| Biased experimental comparison | High / high | Common instance DTO and objectives, same hardware/budget, frozen baselines |
| Schedule instability / trust | Medium / high | Min-change objectives, protected locks, approver diff and rollback |
| Unauthorized disclosure | Medium / high | Scoped RBAC, private preferences, signed exports, audits |
| Campus data unavailable | Medium / high | Synthetic pilot documented as simulated; do not claim institutional impact |
| Unlicensed third-party code reuse | Medium / high | License audit and clean-room reimplementation when necessary |

## 19. Delivery roadmap and exit gates

| Phase | Output | Exit criterion |
| --- | --- | --- |
| 0. Discovery | Sponsor/process owner confirmed; rules & datasets; consent/permission; evaluation plan | Signed requirement matrix and test dataset |
| 1. Platform foundation | Schema, RBAC, imports, policy versions, validation, UI skeleton | Import suite and security role tests pass |
| 2. Joint CP-SAT | Model, independent validator, solver jobs, timetable and publish flow | All hard constraints pass fixture set; reference small instances solvable |
| 3. Repair & diagnostics | Minimal-change objective, disruption workflow, proof-aware explanations | No baseline corruption; repair diff matches verifier |
| 4. ALNS & benchmark | At least 3 operators, adaptive selector, frozen baselines, experiment dashboard | Reproducible benchmark runs and ablations completed |
| 5. Campus UAT | Representative tasks, expert review, remediation | Critical defects closed; approved publication sign-off |
| 6. Handover | Runbook, admin training, source/artifacts, backup/restore and deployment docs | Sponsor accepts handover and ownership |

No calendar dates are committed until campus access, team capacity, and thesis deadlines are confirmed. A frontend-only shell can be started independently but does not establish algorithmic novelty.

## 20. Test strategy and traceability

Test layers: pure model property tests; tiny exhaustive oracles; generated invariant/property tests; solver regression fixtures; ALNS incumbent monotonic-best property; API contract tests; RBAC and negative authorization; import malicious-input tests; concurrent publish races; migration and backup restoration; Playwright role-based E2E; representative user task tests; reproducible benchmarks. Every requirement should map to one or more test IDs in the eventual requirement traceability matrix.

| Test case | Expected result |
| --- | --- |
| Same faculty, overlapping sessions | Joint model rejects overlap; validator detects if manually injected |
| Room closure after publication | Repair never uses closed room; reports forced and elective moves separately |
| No qualified instructor | Coverage warning or proof-aware infeasibility; no invented assignment |
| Solver timeout before proof | Status UNKNOWN; no message saying impossible |
| Unsat conflicting locks | Conflicting constraints shown only if validated/proven by diagnostic model |
| ALNS deteriorating proposal | Best incumbent unchanged; deterioration acceptance does not overwrite best |
| Concurrent publish | Only version meeting expected revision is made official |
| Network restart mid-solve | Job recoverable or marked failed, approved published version survives |
| Faculty reads another faculty private preference | 403 with audit record |
| Exported workbook dangerous cell value | = prefixed as text safely; no formula evaluation |

## 21. Open decisions and discovery sign-off

| Decision | Default recommendation | Status |
| --- | --- | --- |
| Campus sponsor and official approving authority | Campus scheduling office with registrar/campus director oversight | Open |
| Exact PRMSU academic scheduling policies | Request signed rules; never hardcode unconfirmed institutional patterns | Open |
| Single or multiple departments at launch | One representative department pilot, then cross-department resource sharing | Open |
| Faculty load limits and exceptions | Versioned policies from HR/academic manual | Open |
| Scheduling time granularity | 30 minutes unless campus hours require 15-minute slots | Open |
| Partial schedules allowed? | Allow unassigned sentinel for diagnostics only; prohibit publish unless signed exception | Open |
| Repair movement scope | Published meetings count separately by impact class | Open |
| Hosting and data residence | Campus-approved managed deployment and backups | Open |
| Research dataset rights | Signed campus authorization; anonymization SOP | Open |
| Baseline reuse rights | Audit repo LICENSE / obtain permission before source copying | Open |

## 22. SDG alignment and verification

| SDG | Connection | Proposed supporting evidence |
| --- | --- | --- |
| 4 — Quality Education | Reduce mandatory teaching schedule conflicts and preserve documented contact-hour requirements | Published hard-conflict count, uncovered requirements |
| 9 — Industry, Innovation and Infrastructure | Improve infrastructure of institutional scheduling through optimization | Repeatable run logs, adoption and scheduling time metrics |
| 16 — Peace, Justice and Strong Institutions | Audit scheduling changes, enforce role accountability and provide explanations | Immutable approvals, diagnostic task quality |
| 8 — Decent Work and Economic Growth | Respect faculty constraints and distribute workload transparently | Preference fulfillment and stratified workload dispersion |

SDG alignment describes intended contribution, not a verified social impact claim.

### 22.1 Glossary


| Term | Meaning |
|---|---|
| CP-SAT | Constraint Programming–SAT solver in Google OR-Tools |
| ALNS | Adaptive Large Neighborhood Search: destroy-and-repair metaheuristic with adaptive operator weights |
| Joint model | A single optimization model deciding time, room, and faculty simultaneously |
| Phased approach | Sequential solving (e.g., time/rooms first, faculty second) |
| Minimal-change repair | Fixing a schedule after a disruption while changing as few assignments as possible |
| Infeasibility core | A small subset of constraint groups that cannot all hold together |
| Solution hint | A suggested starting assignment given to the solver |
| Soft / Hard constraint | Preference to optimize vs. rule that must never be violated |

## 23. Definition of done and acceptance sign-off

Verified campus rules and named sponsor approved and attached to this PRD.

A minimum viable joint CP-SAT solver is deployed with versioned instances, reproducible runs, and independent validation.

Workflow covers faculty/room/course data, scheduling, admin review, overrides, versioned publication and official export.

Minimal-change repair returns an approved diff without silently changing published data.

ALNS algorithm and ablations implemented and reported even if no significant superiority is found.

Infeasibility and timeouts are represented faithfully; recommendations never misstate proof.

Security, privacy, accessibility and backup checks completed; critical/high-risk findings addressed.

Evaluation reports complete baselines, actual campus vs simulated instance distinctions, all defined metrics and limitations.

Repository README and developer/operator documentation include architecture, dataset schema, migration, deployment and tests.

Institutional sign-off on UAT, published schedule acceptance and handover.

## Appendix A. Mathematical formulations (reference)

Joint assignment: x[e,p] ∈ {0,1} for each eligible (meeting e, placement p). Σ_p x[e,p] + u[e] = 1. Each incompatible resource-time clique C satisfies Σ_(e,p)∈C x[e,p] ≤ 1. Faculty loads satisfy Σ_e,p hours(e)*x[e,p]*I(faculty(p)=f) ≤ approved_cap[f]. Minimize lexicographically (Σ_e u[e], rule-relaxation cost, movement count if repair, normalized preference/fairness/room penalties).

Repair difference: y[e] = 1 if new placement ≠ baseline placement. Enforce y[e] ≥ x[e,p] for every p ≠ baseline_e, and y[e] ≥ u[e] for previously assigned requirements if unassignment allowed. Minimize Σ_e y[e] before distance/quality, distinguishing forced and elective movement in reporting.

Evaluation delta: relative improvement (%) = 100 × (baseline penalty − candidate penalty) / baseline penalty for baseline penalty > 0. If zero, report absolute change and mark percentage undefined. Feasibility success is binary per run; distinguish valid incumbent from optimum proof.

## Appendix B. Independent implementation and research integrity

Implement the proposed system and experimental baselines using documented algorithm specifications and approved PRMSU Sta. Cruz requirements. Record implementation versions, dependencies, licenses, datasets and experimental parameters. Cite relevant scholarly literature and any third-party material actually used in the final thesis. This PRD does not establish proven novelty or authorize third-party code reuse.
