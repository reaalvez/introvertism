-- SchedWeave Baseline PostgreSQL 19 Schema (PRD v2.1 §12 + AES-256-GCM at rest)
--
-- Encryption policy:
--   Every domain record stores its sensitive & business attributes inside
--   AES-256-GCM encrypted BYTEA columns (`encrypted_payload`) authenticated with
--   AAD = `schedweave|<table>|encrypted_payload|<id>` (or logical context).
--   Columns kept outside ciphertext are strictly structural keys, foreign keys,
--   workflow state enums, optimistic-concurrency revisions, timestamps,
--   cryptographic content hashes, and keyed HMAC-SHA256 blind indexes (`*_blind_idx`)
--   required for referential integrity and O(1) uniqueness checks.

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. Identity, RBAC & Department Scoping (PRD §7.1, §12)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    auth_subject_blind_idx TEXT NOT NULL UNIQUE,
    email_blind_idx TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Disabled', 'Invited')),
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: email, display_name, avatar_initials, auth_subject
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS departments (
    id BIGSERIAL PRIMARY KEY,
    code_blind_idx TEXT NOT NULL UNIQUE,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: code, name, college
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS role_assignments (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (
        role IN ('Administrator', 'Registrar', 'Coordinator', 'Faculty', 'Researcher', 'Student', 'SystemAdmin')
    ),
    department_id BIGINT REFERENCES departments(id) ON DELETE CASCADE,
    granted_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE NULLS NOT DISTINCT (user_id, role, department_id)
);

-- ---------------------------------------------------------------------------
-- 2. Academic Calendar & Terms (PRD FR-02, FR-DATA-4, §12)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS terms (
    id BIGSERIAL PRIMARY KEY,
    code_blind_idx TEXT NOT NULL UNIQUE,
    timezone TEXT NOT NULL DEFAULT 'Asia/Manila',
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    official_version_id BIGINT, -- FK added after schedule_versions creation
    revision INTEGER NOT NULL DEFAULT 1,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: code, label, semester, dates, slot_granularity_min, breaks, campus_hours
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS academic_days (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    day_index SMALLINT NOT NULL CHECK (day_index BETWEEN 0 AND 6),
    is_teaching_day BOOLEAN NOT NULL DEFAULT TRUE,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: day_name, operating_windows, holidays, breaks
    UNIQUE (term_id, day_index)
);

-- ---------------------------------------------------------------------------
-- 3. Catalog, Sections, Offerings & Meeting Requirements (PRD FR-03, §9.1, §12)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS programs (
    id BIGSERIAL PRIMARY KEY,
    department_id BIGINT NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    code_blind_idx TEXT NOT NULL UNIQUE,
    readiness_status TEXT NOT NULL DEFAULT 'Draft' CHECK (readiness_status IN ('Draft', 'Review', 'Ready')),
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: code, name, degree_level
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS courses (
    id BIGSERIAL PRIMARY KEY,
    department_id BIGINT REFERENCES departments(id) ON DELETE SET NULL,
    program_id BIGINT REFERENCES programs(id) ON DELETE SET NULL,
    code_blind_idx TEXT NOT NULL UNIQUE,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: code, title, units, lecture_hours, lab_hours, required_room_type, equipment
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sections (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    program_id BIGINT NOT NULL REFERENCES programs(id) ON DELETE RESTRICT,
    name_blind_idx TEXT NOT NULL,
    year_level SMALLINT NOT NULL CHECK (year_level BETWEEN 1 AND 6),
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: name, expected_size, cohort_tags, permitted_window
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (term_id, name_blind_idx)
);

CREATE TABLE IF NOT EXISTS offerings (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE RESTRICT,
    section_id BIGINT NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    merged_group_key TEXT, -- optional identifier linking cross-listed/merged sections (H10)
    modality TEXT NOT NULL DEFAULT 'Onsite' CHECK (modality IN ('Onsite', 'Online', 'Hybrid')),
    is_mandatory BOOLEAN NOT NULL DEFAULT TRUE,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: enrollment_cap, coupling_rules, notes
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (term_id, course_id, section_id)
);

CREATE TABLE IF NOT EXISTS meeting_requirements (
    id BIGSERIAL PRIMARY KEY,
    offering_id BIGINT NOT NULL REFERENCES offerings(id) ON DELETE CASCADE,
    meeting_kind TEXT NOT NULL DEFAULT 'Lecture' CHECK (meeting_kind IN ('Lecture', 'Laboratory', 'Combined')),
    weekly_count SMALLINT NOT NULL DEFAULT 1 CHECK (weekly_count > 0),
    duration_minutes SMALLINT NOT NULL DEFAULT 60 CHECK (duration_minutes > 0),
    modality TEXT NOT NULL DEFAULT 'Onsite' CHECK (modality IN ('Onsite', 'Online', 'Hybrid')),
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: required_room_type, equipment, same_faculty_required, pinned_slot
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- 4. Faculty, Qualifications, Preferences & Rooms (PRD FR-04, FR-05, FR-13)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS faculty (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT UNIQUE REFERENCES users(id) ON DELETE SET NULL,
    department_id BIGINT NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    employee_code_blind_idx TEXT UNIQUE,
    employment_status TEXT NOT NULL DEFAULT 'FullTime'
        CHECK (employment_status IN ('FullTime', 'PartTime', 'Visiting', 'OnLeave')),
    availability_status TEXT NOT NULL DEFAULT 'Available'
        CHECK (availability_status IN ('Available', 'Limited', 'Unavailable')),
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: full_name, initials, specialization, max_units, deloading_units, max_consecutive_hours
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS faculty_qualifications (
    faculty_id BIGINT NOT NULL REFERENCES faculty(id) ON DELETE CASCADE,
    course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    proficiency_level SMALLINT NOT NULL DEFAULT 1 CHECK (proficiency_level BETWEEN 1 AND 5),
    is_override_only BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (faculty_id, course_id)
);

CREATE TABLE IF NOT EXISTS faculty_preferences (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    faculty_id BIGINT NOT NULL REFERENCES faculty(id) ON DELETE CASCADE,
    submission_status TEXT NOT NULL DEFAULT 'Draft' CHECK (submission_status IN ('Draft', 'Submitted', 'Locked')),
    expires_at TIMESTAMPTZ,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: hard_unavailable_slots, ranked_slot_preferences, days_off, preferred_courses, comments
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (term_id, faculty_id)
);

CREATE TABLE IF NOT EXISTS faculty_change_requests (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    faculty_id BIGINT NOT NULL REFERENCES faculty(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Approved', 'Rejected')),
    reviewed_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: request_type, reason, target_event_id, review_notes
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rooms (
    id BIGSERIAL PRIMARY KEY,
    code_blind_idx TEXT NOT NULL UNIQUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: code, room_type, capacity, building, features, accessibility, shared_departments
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS room_unavailability (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    room_id BIGINT NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    reason_kind TEXT NOT NULL DEFAULT 'Closure' CHECK (reason_kind IN ('Closure', 'Maintenance', 'InstitutionalEvent')),
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: day_index, start_time, end_time, date_range, reason
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- 5. Policy Versions & Rules H01-H10 / Soft Weights (PRD FR-06, §9.2-9.4)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS policies (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    version_tag TEXT NOT NULL,
    policy_hash TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Draft' CHECK (status IN ('Draft', 'Approved', 'Archived')),
    effective_date DATE,
    approved_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: description, normalization_policy, preset_name, approval_notes
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (term_id, version_tag)
);

CREATE TABLE IF NOT EXISTS policy_rules (
    id BIGSERIAL PRIMARY KEY,
    policy_version_id BIGINT NOT NULL REFERENCES policies(id) ON DELETE CASCADE,
    rule_key TEXT NOT NULL, -- e.g. H01..H10, S_UNASSIGNED, S_PREF, S_FAIRNESS, S_GAPS, S_ROOM, S_STUDENT, S_INSTABILITY
    severity TEXT NOT NULL CHECK (severity IN ('Hard', 'Soft')),
    is_relaxable BOOLEAN NOT NULL DEFAULT FALSE,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    weight INTEGER CHECK (weight IS NULL OR (weight >= 0 AND weight <= 1000)),
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: human_name, scope, detail, parameters
    UNIQUE (policy_version_id, rule_key)
);

-- ---------------------------------------------------------------------------
-- 6. Immutable Schedule Instances & Durable Solver Queue (PRD §8.3, §11, §12)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS schedule_instances (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    policy_version_id BIGINT NOT NULL REFERENCES policies(id) ON DELETE RESTRICT,
    normalized_input_hash TEXT NOT NULL,
    created_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: frozen canonical InstanceDTO snapshot or encrypted object URI
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (term_id, policy_version_id, normalized_input_hash)
);

CREATE TABLE IF NOT EXISTS solver_runs (
    id BIGSERIAL PRIMARY KEY,
    run_code TEXT NOT NULL UNIQUE,
    idempotency_key TEXT UNIQUE,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    instance_id BIGINT NOT NULL REFERENCES schedule_instances(id) ON DELETE RESTRICT,
    policy_version_id BIGINT NOT NULL REFERENCES policies(id) ON DELETE RESTRICT,
    baseline_version_id BIGINT, -- set for repair runs / warm-start hints
    algorithm TEXT NOT NULL CHECK (
        algorithm IN (
            'joint_cpsat_alns',
            'joint_cpsat',
            'joint_cpsat_fixed_lns',
            'phased_cpsat',
            'plain_ga',
            'minimal_change_repair',
            'infeasibility_diagnostic'
        )
    ),
    status TEXT NOT NULL DEFAULT 'QUEUED' CHECK (
        status IN ('QUEUED', 'RUNNING', 'FEASIBLE', 'OPTIMAL', 'INFEASIBLE', 'UNKNOWN', 'FAILED', 'CANCELLED', 'MODEL_INVALID')
    ),
    seed BIGINT NOT NULL DEFAULT 42,
    allocated_time_seconds INTEGER NOT NULL DEFAULT 300 CHECK (allocated_time_seconds > 0),
    solver_version TEXT NOT NULL DEFAULT 'joint-v0.8.2',
    input_hash TEXT NOT NULL,
    policy_hash TEXT NOT NULL,
    validated_hard_conflicts INTEGER,
    is_independently_validated BOOLEAN NOT NULL DEFAULT FALSE,
    -- PostgreSQL-backed durable queue lease columns (PRD §11)
    lease_owner TEXT,
    lease_expires_at TIMESTAMPTZ,
    cancel_requested BOOLEAN NOT NULL DEFAULT FALSE,
    created_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: solver_config, termination_reason, objective_components, bounds, logs, compute_profile
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS run_metrics (
    id BIGSERIAL PRIMARY KEY,
    solver_run_id BIGINT NOT NULL REFERENCES solver_runs(id) ON DELETE CASCADE,
    iteration INTEGER NOT NULL DEFAULT 0,
    elapsed_seconds NUMERIC(10, 3) NOT NULL DEFAULT 0,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: operator, weight, neighborhood_size, candidate_obj, current_obj, best_obj, reward, cpu, memory
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- 7. Schedule Versions, Events & Workflow State (PRD FR-11, FR-12, §12)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS schedule_versions (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    parent_version_id BIGINT REFERENCES schedule_versions(id) ON DELETE SET NULL,
    solver_run_id BIGINT REFERENCES solver_runs(id) ON DELETE SET NULL,
    state TEXT NOT NULL DEFAULT 'Draft'
        CHECK (state IN ('Draft', 'InReview', 'Approved', 'Published', 'Superseded')),
    revision INTEGER NOT NULL DEFAULT 1, -- optimistic concurrency guard (409 on stale)
    is_hard_validated BOOLEAN NOT NULL DEFAULT FALSE,
    created_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    published_at TIMESTAMPTZ,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: label, summary_metrics, unassigned_report, notes
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE terms
    DROP CONSTRAINT IF EXISTS fk_terms_official_version;
ALTER TABLE terms
    ADD CONSTRAINT fk_terms_official_version
    FOREIGN KEY (official_version_id) REFERENCES schedule_versions(id) ON DELETE SET NULL;

ALTER TABLE solver_runs
    DROP CONSTRAINT IF EXISTS fk_solver_runs_baseline_version;
ALTER TABLE solver_runs
    ADD CONSTRAINT fk_solver_runs_baseline_version
    FOREIGN KEY (baseline_version_id) REFERENCES schedule_versions(id) ON DELETE SET NULL;

CREATE TABLE IF NOT EXISTS schedule_events (
    id BIGSERIAL PRIMARY KEY,
    version_id BIGINT NOT NULL REFERENCES schedule_versions(id) ON DELETE CASCADE,
    offering_id BIGINT REFERENCES offerings(id) ON DELETE SET NULL,
    meeting_requirement_id BIGINT REFERENCES meeting_requirements(id) ON DELETE SET NULL,
    faculty_id BIGINT REFERENCES faculty(id) ON DELETE SET NULL,
    room_id BIGINT REFERENCES rooms(id) ON DELETE SET NULL,
    day_index SMALLINT CHECK (day_index BETWEEN 0 AND 6),
    start_slot SMALLINT CHECK (start_slot >= 0),
    duration_slots SMALLINT CHECK (duration_slots > 0),
    is_pinned BOOLEAN NOT NULL DEFAULT FALSE,
    is_unassigned BOOLEAN NOT NULL DEFAULT FALSE,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: course_code, title, section, faculty_name, room_code, start_time, end_time, color, override_reason
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- 8. Disruptions, Minimal-Change Repair & Infeasibility Diagnostics (PRD §10.4-10.5)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS disruptions (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    baseline_version_id BIGINT NOT NULL REFERENCES schedule_versions(id) ON DELETE CASCADE,
    disruption_type TEXT NOT NULL CHECK (
        disruption_type IN ('FacultyUnavailable', 'RoomClosure', 'SlotBlocked', 'SectionChange', 'ClassCancelled', 'ManualOverrideFix')
    ),
    status TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'Repaired', 'Dismissed')),
    reported_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: affected_resources, protection_scope, frozen_event_ids, repair_budget, notes
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS repair_changes (
    id BIGSERIAL PRIMARY KEY,
    disruption_id BIGINT NOT NULL REFERENCES disruptions(id) ON DELETE CASCADE,
    solver_run_id BIGINT NOT NULL REFERENCES solver_runs(id) ON DELETE CASCADE,
    candidate_version_id BIGINT REFERENCES schedule_versions(id) ON DELETE SET NULL,
    change_kind TEXT NOT NULL CHECK (change_kind IN ('Forced', 'Ripple', 'Added', 'Removed')),
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: event_title, before_placement, after_placement, reason, impacted_stakeholders
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS infeasibility_diagnostics (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    solver_run_id BIGINT REFERENCES solver_runs(id) ON DELETE SET NULL,
    diagnostic_status TEXT NOT NULL CHECK (diagnostic_status IN ('PROVEN_INFEASIBLE', 'PRECHECK_FAILED', 'UNKNOWN_TIME_LIMIT')),
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: conflict_rule_groups, candidate_relaxations, proof_confidence_note
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- 9. Reviews, Approvals, Immutable Audit Chain, Imports, Exports, Experiments & Notifications
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reviews_approvals (
    id BIGSERIAL PRIMARY KEY,
    schedule_version_id BIGINT NOT NULL REFERENCES schedule_versions(id) ON DELETE CASCADE,
    department_id BIGINT REFERENCES departments(id) ON DELETE SET NULL,
    action TEXT NOT NULL CHECK (action IN ('SubmitReview', 'DepartmentApprove', 'Approve', 'Reject', 'Publish')),
    actor_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: reason, checklist_snapshot
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_events (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT REFERENCES terms(id) ON DELETE SET NULL,
    actor_user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('Success', 'Denied', 'Failed')),
    old_hash TEXT,
    new_hash TEXT,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: actor_name, actor_initials, category, description, reason, ip_address
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS import_batches (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    idempotency_key TEXT UNIQUE,
    status TEXT NOT NULL DEFAULT 'Previewed' CHECK (status IN ('Previewed', 'Committed', 'Failed')),
    uploaded_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    file_sha256 TEXT NOT NULL,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: filename, field_mapping, validation_errors, row_counts
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    committed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS export_artifacts (
    id BIGSERIAL PRIMARY KEY,
    schedule_version_id BIGINT NOT NULL REFERENCES schedule_versions(id) ON DELETE CASCADE,
    export_format TEXT NOT NULL CHECK (export_format IN ('xlsx', 'csv', 'pdf', 'ics')),
    content_sha256 TEXT NOT NULL,
    requested_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: signed_token_meta, storage_uri, export_metadata
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS experiments (
    id BIGSERIAL PRIMARY KEY,
    term_id BIGINT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
    instance_id BIGINT NOT NULL REFERENCES schedule_instances(id) ON DELETE RESTRICT,
    code_commit_sha TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Queued' CHECK (status IN ('Queued', 'Running', 'Completed', 'Failed')),
    created_by BIGINT REFERENCES users(id) ON DELETE SET NULL,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: name, experiment_code (E1-E6), algorithms, seeds, budget, hardware_profile
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS benchmark_results (
    id BIGSERIAL PRIMARY KEY,
    experiment_id BIGINT NOT NULL REFERENCES experiments(id) ON DELETE CASCADE,
    solver_run_id BIGINT REFERENCES solver_runs(id) ON DELETE SET NULL,
    algorithm TEXT NOT NULL,
    paired_seed BIGINT NOT NULL,
    is_feasible BOOLEAN NOT NULL DEFAULT FALSE,
    hard_conflicts INTEGER NOT NULL DEFAULT 0,
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: penalty_components, runtime_seconds, peak_ram_mb, unassigned_count, repair_moves
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS notifications (
    id BIGSERIAL PRIMARY KEY,
    dedupe_key TEXT NOT NULL UNIQUE,
    recipient_user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    schedule_version_id BIGINT REFERENCES schedule_versions(id) ON DELETE SET NULL,
    channel TEXT NOT NULL DEFAULT 'in_app' CHECK (channel IN ('in_app', 'email')),
    status TEXT NOT NULL DEFAULT 'Queued' CHECK (status IN ('Queued', 'Sent', 'Read', 'Failed')),
    encryption_key_id TEXT NOT NULL DEFAULT 'v1',
    encrypted_payload BYTEA NOT NULL, -- AES-256-GCM: subject, body, impacted_events
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    sent_at TIMESTAMPTZ
);

-- ---------------------------------------------------------------------------
-- Indexes for queue polling, relational joins, and audit timelines
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_role_assignments_user ON role_assignments(user_id);
CREATE INDEX IF NOT EXISTS idx_sections_term ON sections(term_id);
CREATE INDEX IF NOT EXISTS idx_offerings_term ON offerings(term_id);
CREATE INDEX IF NOT EXISTS idx_solver_runs_queue ON solver_runs(status, lease_expires_at, created_at);
CREATE INDEX IF NOT EXISTS idx_schedule_events_version_slot ON schedule_events(version_id, day_index, start_slot);
CREATE INDEX IF NOT EXISTS idx_schedule_events_room_slot ON schedule_events(version_id, room_id, day_index, start_slot);
CREATE INDEX IF NOT EXISTS idx_schedule_events_faculty_slot ON schedule_events(version_id, faculty_id, day_index, start_slot);
CREATE INDEX IF NOT EXISTS idx_audit_events_created_at ON audit_events(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_benchmark_results_experiment ON benchmark_results(experiment_id);

COMMIT;
