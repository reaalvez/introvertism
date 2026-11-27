import { apiDownloadFile, apiRequest } from "@/lib/apiClient";

export type ApiScheduleEvent = {
  id: number;
  version_id: number;
  offering_id: number | null;
  course_code: string;
  title: string;
  section: string;
  faculty_id: number | null;
  faculty_name: string | null;
  room_id: number | null;
  room_code: string | null;
  day_index: number | null;
  start_time: string | null;
  end_time: string | null;
  duration_slots?: number;
  lecture_hours?: number | null;
  lab_hours?: number | null;
  session_index?: number;
  weekly_count?: number;
  is_pinned: boolean;
  is_unassigned: boolean;
  color: "blue" | "gold" | "teal" | "violet";
};

export type ApiScheduleVersion = {
  id: number;
  term_id: number;
  solver_run_id?: number | null;
  state: "Draft" | "InReview" | "Approved" | "Published" | "Superseded";
  revision: number;
  label: string;
  notes?: string | null;
  is_hard_validated: boolean;
  event_count?: number;
  published_at?: string | null;
  created_at?: string;
  updated_at: string;
};

export type ApiScheduleDetail = {
  version: ApiScheduleVersion;
  day_dates: Record<string, string>;
  sections: string[];
  rooms: { id: number; code: string }[];
  faculty: { id: number; full_name: string }[];
  events: ApiScheduleEvent[];
};

export type ApiSolverRun = {
  id: number;
  run_code: string;
  term_id: number;
  instance_id: number;
  algorithm: string;
  status: string;
  seed: number;
  allocated_time_seconds: number;
  solver_version: string;
  input_hash: string;
  policy_hash: string;
  validated_hard_conflicts: number | null;
  is_independently_validated: boolean;
  objective: {
    unassigned_count: number;
    total_weighted_penalty: number;
    faculty_preference_penalty: number;
    fairness_penalty: number;
    gap_penalty: number;
    room_use_penalty: number;
  } | null;
  created_at: string;
};

export type ApiRunMetric = {
  id: number;
  iteration: number;
  elapsed_seconds: number;
  operator: string;
  candidate_obj: number;
  best_obj: number;
  reward: number;
  message: string;
  recorded_at: string;
};

export function fetchActiveScheduleEvents(): Promise<ApiScheduleEvent[]> {
  return apiRequest<ApiScheduleEvent[]>("/schedules/active");
}

export function fetchScheduleDetail(versionId?: number): Promise<ApiScheduleDetail> {
  const qs = versionId ? `?version_id=${versionId}` : "";
  return apiRequest<ApiScheduleDetail>(`/schedules/active/detail${qs}`);
}

export function fetchScheduleVersions(): Promise<ApiScheduleVersion[]> {
  return apiRequest<ApiScheduleVersion[]>("/schedules/versions");
}

export function applyScheduleOverride(
  versionId: number,
  payload: {
    expected_revision: number;
    event_id: number;
    day_index: number;
    start_slot: number;
    room_id?: number | null;
    faculty_id?: number | null;
    pin_event?: boolean;
    reason: string;
  },
): Promise<{ message: string; version_id: number; new_revision: number; event_id: number }> {
  return apiRequest(`/schedules/${versionId}/overrides`, {
    method: "POST",
    body: payload,
  });
}

export function transitionScheduleVersion(
  versionId: number,
  action: "submit-review" | "approve" | "publish",
  expectedRevision: number,
  reason?: string,
): Promise<{ message: string }> {
  return apiRequest(`/schedules/${versionId}/${action}`, {
    method: "POST",
    body: { expected_revision: expectedRevision, reason },
  });
}

export function fetchSolverRuns(): Promise<ApiSolverRun[]> {
  return apiRequest<ApiSolverRun[]>("/solver-runs");
}

export function createSolverRun(payload: {
  term_id: number;
  instance_id: number;
  algorithm: string;
  seed: number;
  allocated_time_seconds: number;
  baseline_version_id?: number | null;
  config?: Record<string, unknown>;
}): Promise<ApiSolverRun> {
  return apiRequest<ApiSolverRun>("/solver-runs", { method: "POST", body: payload });
}

export function fetchSolverRun(runId: number): Promise<ApiSolverRun> {
  return apiRequest<ApiSolverRun>(`/solver-runs/${runId}`);
}

export function cancelSolverRun(runId: number): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/solver-runs/${runId}/cancel`, {
    method: "POST",
  });
}

export function fetchSolverRunMetrics(runId: number): Promise<ApiRunMetric[]> {
  return apiRequest<ApiRunMetric[]>(`/solver-runs/${runId}/metrics`);
}

export async function downloadScheduleCsv(versionId: number): Promise<void> {
  await apiDownloadFile(`/exports/${versionId}/download.csv`, `schedweave-v${versionId}.csv`);
}

export async function downloadScheduleXlsx(versionId: number): Promise<void> {
  await apiDownloadFile(`/exports/${versionId}/download.xlsx`, `schedweave-v${versionId}.xlsx`);
}
