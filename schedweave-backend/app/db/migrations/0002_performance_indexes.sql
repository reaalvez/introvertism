-- Performance indexes for high-concurrency reads, joins, and dashboard/portal queries

BEGIN;

CREATE INDEX IF NOT EXISTS idx_terms_active_id ON terms(is_active DESC, id ASC);
CREATE INDEX IF NOT EXISTS idx_rooms_active_id ON rooms(is_active, id);
CREATE INDEX IF NOT EXISTS idx_faculty_department ON faculty(department_id);

CREATE INDEX IF NOT EXISTS idx_faculty_change_requests_term_status
    ON faculty_change_requests(term_id, status, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_faculty_change_requests_term_faculty
    ON faculty_change_requests(term_id, faculty_id, created_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_notifications_recipient_created
    ON notifications(recipient_user_id, created_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_schedule_versions_term_state_updated
    ON schedule_versions(term_id, state, updated_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_solver_runs_term_created
    ON solver_runs(term_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_run_metrics_run_iter
    ON run_metrics(solver_run_id, iteration DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_room_unavailability_term_room
    ON room_unavailability(term_id, room_id);
CREATE INDEX IF NOT EXISTS idx_reviews_approvals_version_action
    ON reviews_approvals(schedule_version_id, action, department_id);

CREATE INDEX IF NOT EXISTS idx_policies_term_status_id
    ON policies(term_id, status, id DESC);
CREATE INDEX IF NOT EXISTS idx_policy_rules_version_severity
    ON policy_rules(policy_version_id, severity, rule_key);

CREATE INDEX IF NOT EXISTS idx_meeting_requirements_offering
    ON meeting_requirements(offering_id, id);
CREATE INDEX IF NOT EXISTS idx_offerings_section ON offerings(section_id);
CREATE INDEX IF NOT EXISTS idx_offerings_course ON offerings(course_id);

CREATE INDEX IF NOT EXISTS idx_schedule_events_version_assigned_faculty
    ON schedule_events(version_id, faculty_id) WHERE is_unassigned = FALSE;
CREATE INDEX IF NOT EXISTS idx_schedule_events_version_assigned_room
    ON schedule_events(version_id, room_id) WHERE is_unassigned = FALSE;

CREATE INDEX IF NOT EXISTS idx_audit_events_created_id
    ON audit_events(created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_schedule_instances_term_id
    ON schedule_instances(term_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_disruptions_term_created
    ON disruptions(term_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_repair_changes_run_id
    ON repair_changes(solver_run_id, id);
CREATE INDEX IF NOT EXISTS idx_infeasibility_diagnostics_term_created
    ON infeasibility_diagnostics(term_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_experiments_term_created
    ON experiments(term_id, created_at DESC, id DESC);

COMMIT;
