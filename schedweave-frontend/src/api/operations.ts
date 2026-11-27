import { apiDownloadFile, apiRequest } from "@/lib/apiClient";
import type { PreferenceLevelOption } from "@/config/calendar";

export type ApiDisruptionsContext = {
  term_id: number;
  baseline: {
    id: number;
    state: string;
    revision: number;
    label: string;
    event_count: number;
  } | null;
  rooms: { id: number; code: string }[];
  faculty: { id: number; full_name: string }[];
  disruptions: {
    id: number;
    disruption_type: string;
    status: string;
    notes: string;
    impact: Record<string, number>;
    created_at: string;
  }[];
};

export type ApiDisruptionCreated = {
  id: number;
  term_id: number;
  baseline_version_id: number;
  disruption_type: string;
  status: string;
  impact: {
    affected_events: number;
    affected_faculty: number;
    affected_sections: number;
    affected_rooms: number;
    total_baseline_events: number;
  };
  affected_event_titles: string[];
};

export type ApiRepairDiffItem = {
  title: string;
  before: string;
  after: string;
  reason: string;
  kind: "Forced" | "Ripple" | "Added" | "Removed";
};

export type ApiRepairResult = {
  run_id: number;
  run_code: string;
  candidate_version_id: number;
  disruption_id: number;
  forced_count: number;
  ripple_count: number;
  preserved_count: number;
  diff: ApiRepairDiffItem[];
};

export type ApiDiagnosticSummary = {
  id?: number;
  term_id: number;
  diagnostic_status: string;
  headline: string;
  summary: string;
  confidence: string;
  confidence_note: string;
  snapshot_code: string;
  policy_tag: string;
  conflict_rule_groups: {
    rule_key: string;
    human_name: string;
    detail: string;
    affected_count: number;
    evidence_kind: string;
  }[];
  candidate_relaxations: {
    title: string;
    effect: string;
    impact: string;
    requires_approval: boolean;
  }[];
};

export type ApiAnalyticsSummary = {
  term_id: number;
  version_id: number | null;
  versions: { id: number; state: string; revision: number; label: string }[];
  coverage_percent: number;
  placed_count: number;
  unassigned_count: number;
  total_offerings: number;
  mean_faculty_load: number;
  mad_units: number;
  room_utilization_percent: number;
  peak_day: string;
  peak_day_percent: number;
  soft_penalty: number;
  solver_run_code: string;
};

export type ApiWorkloadAnalytics = {
  version_id: number | null;
  mean_units: number;
  mad_units: number;
  gini: number;
  faculty: {
    faculty_id: number;
    name: string;
    initials: string;
    units: number;
    max_units: number;
  }[];
};

export type ApiRoomUtilizationAnalytics = {
  version_id: number | null;
  time_labels: string[];
  active_rooms: number;
  days: { day: string; slots: number[] }[];
};

export type ApiObjectiveTraceAnalytics = {
  run_id: number | null;
  run_code: string;
  objective_trace: {
    iteration: number;
    elapsed_seconds: number;
    best_obj: number;
    operator: string;
  }[];
};

export type ApiBenchmarkMethod = {
  algorithm: string;
  name: string;
  role: string;
  runs: number;
  feasibility_rate: string;
  median_penalty: string;
  median_runtime: string;
  hard_conflicts: string;
};

export type ApiExperiment = {
  id: number;
  code: string;
  name: string;
  experiment_code: string;
  dataset_label: string;
  snapshot_code: string;
  policy_tag: string;
  status: string;
  algorithms: string[];
  seeds: number[];
  completed_runs?: number;
  total_planned_runs?: number;
  time_limit_seconds: number;
  reproducibility: { label: string; value: string }[];
  methods: ApiBenchmarkMethod[];
  created_at: string;
};

export type ApiPortalSchedule = {
  term_id: number;
  term_label: string;
  semester: string;
  version_id: number | null;
  version_badge: string;
  profile: {
    faculty_id: number;
    full_name: string;
    initials: string;
    department: string;
    employment_status: string;
    assigned_units: number;
    max_units: number;
  };
  events: {
    id: number;
    code: string;
    title: string;
    section: string;
    room: string;
    day: string;
    day_index: number;
    time: string;
    end_time: string;
    color: "blue" | "gold" | "teal" | "violet";
    status: string;
  }[];
  preference_score: number;
  preference_summary: string[];
};

export type ApiPortalPreferences = {
  term_id: number;
  faculty_id: number;
  submission_status: string;
  slots: { day_index: number; start_time: string; level: PreferenceLevelOption; rank?: number | null }[];
  comments: string;
  updated_at: string | null;
};

export type ApiPortalRequest = {
  id: number;
  status: string;
  request_type: string;
  course_code: string;
  reason: string;
  created_at: string;
};

export function fetchDisruptionsContext(): Promise<ApiDisruptionsContext> {
  return apiRequest<ApiDisruptionsContext>("/disruptions");
}

export function createDisruption(payload: {
  term_id: number;
  baseline_version_id: number;
  disruption_type: string;
  affected_resource_ids: number[];
  max_moved_events?: number;
  notes?: string;
}): Promise<ApiDisruptionCreated> {
  return apiRequest<ApiDisruptionCreated>("/disruptions", { method: "POST", body: payload });
}

export function runRepair(payload: {
  baseline_version_id: number;
  disruption_id: number;
  allocated_time_seconds?: number;
  seed?: number;
}): Promise<ApiRepairResult> {
  return apiRequest<ApiRepairResult>("/repairs", { method: "POST", body: payload });
}

export function approveRepairRun(runId: number): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/repairs/${runId}/approve`, { method: "POST" });
}

export function fetchDiagnosticSummary(): Promise<ApiDiagnosticSummary> {
  return apiRequest<ApiDiagnosticSummary>("/diagnostics/active/summary");
}

export function runTermDiagnosis(termId: number): Promise<ApiDiagnosticSummary> {
  return apiRequest<ApiDiagnosticSummary>(`/diagnostics/${termId}/diagnose`, { method: "POST" });
}

export function fetchAnalyticsSummary(versionId?: number): Promise<ApiAnalyticsSummary> {
  const qs = versionId ? `?version_id=${versionId}` : "";
  return apiRequest<ApiAnalyticsSummary>(`/analytics/summary${qs}`);
}

export function fetchWorkloadAnalytics(versionId?: number): Promise<ApiWorkloadAnalytics> {
  const qs = versionId ? `?version_id=${versionId}` : "";
  return apiRequest<ApiWorkloadAnalytics>(`/analytics/workload${qs}`);
}

export function fetchRoomUtilizationAnalytics(versionId?: number): Promise<ApiRoomUtilizationAnalytics> {
  const qs = versionId ? `?version_id=${versionId}` : "";
  return apiRequest<ApiRoomUtilizationAnalytics>(`/analytics/room-utilization${qs}`);
}

export function fetchObjectiveTraceAnalytics(versionId?: number): Promise<ApiObjectiveTraceAnalytics> {
  const qs = versionId ? `?version_id=${versionId}` : "";
  return apiRequest<ApiObjectiveTraceAnalytics>(`/analytics/conflict-heatmap${qs}`);
}

export function fetchExperiments(): Promise<ApiExperiment[]> {
  return apiRequest<ApiExperiment[]>("/experiments");
}

export function createExperiment(payload: {
  term_id: number;
  instance_id: number;
  name: string;
  experiment_code: "E1" | "E2" | "E3" | "E4" | "E5" | "E6";
  algorithms: string[];
  seeds: number[];
  completed_runs?: number;
  total_planned_runs?: number;
  time_limit_seconds: number;
}): Promise<{ id: number; code: string; name: string; status: string; methods: ApiBenchmarkMethod[] }> {
  return apiRequest("/experiments", { method: "POST", body: payload });
}

export function cancelExperiment(experimentId: number): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/experiments/${experimentId}/cancel`, {
    method: "POST",
  });
}

export async function downloadExperimentCsv(experimentId: number): Promise<void> {
  await apiDownloadFile(
    `/exports/experiments/${experimentId}/download.csv`,
    `schedweave-experiment-${experimentId}.csv`,
  );
}

export function fetchPortalSchedule(): Promise<ApiPortalSchedule> {
  return apiRequest<ApiPortalSchedule>("/portal/schedule");
}

export function fetchPortalPreferences(): Promise<ApiPortalPreferences> {
  return apiRequest<ApiPortalPreferences>("/portal/preferences");
}

export function savePortalPreferences(payload: {
  term_id?: number;
  slots: { day_index: number; start_time: string; level: PreferenceLevelOption }[];
  comments?: string;
}): Promise<{ message: string }> {
  return apiRequest<{ message: string }>("/portal/preferences", { method: "PUT", body: payload });
}

export function fetchPortalRequests(): Promise<ApiPortalRequest[]> {
  return apiRequest<ApiPortalRequest[]>("/portal/requests");
}

export function createPortalRequest(payload: {
  term_id?: number;
  request_type: string;
  course_code?: string;
  reason: string;
}): Promise<ApiPortalRequest> {
  return apiRequest<ApiPortalRequest>("/portal/requests", { method: "POST", body: payload });
}
