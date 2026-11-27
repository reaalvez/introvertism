import { apiRequest } from "@/lib/apiClient";
import type { PageId } from "@/types/navigation";

export type ApiAuditEvent = {
  id: number;
  action: string;
  resource_type: string;
  resource_id: string;
  outcome: "Success" | "Denied" | "Failed";
  actor_name: string;
  actor_initials: string;
  category: string;
  description: string;
  old_hash: string | null;
  new_hash: string | null;
  created_at: string;
};

export type ApiDashboardOverview = {
  term_id: number;
  term_label: string;
  semester: string;
  version_id: number | null;
  version_label: string;
  version_state: string;
  version_revision: number;
  metrics: {
    coverage_percent: number;
    placed_events: number;
    total_offerings: number;
    unassigned_events: number;
    hard_conflicts: number;
    is_hard_validated: boolean;
    faculty_assigned: number;
    faculty_total: number;
    room_utilization_percent: number;
    active_rooms: number;
    total_rooms: number;
  };
  active_solver_job: {
    id: number;
    run_code: string;
    algorithm: string;
    status: string;
    progress_percent: number;
    stage_label: string;
    elapsed_seconds: number;
    best_penalty: number;
    iteration: number;
    status_message: string;
  } | null;
  attention_items: {
    page: PageId;
    tone: "amber" | "red" | "blue";
    title: string;
    detail: string;
  }[];
};

export type ApiReadinessResponse = {
  term_id: number;
  term_label: string;
  semester: string;
  version_id: number | null;
  version_state: string;
  version_badge: string;
  steps: {
    title: string;
    detail: string;
    completed: boolean;
  }[];
};

export type ApiNotification = {
  id: number;
  schedule_version_id: number | null;
  channel: string;
  status: string;
  subject: string;
  body: string;
  created_at: string;
};

export function fetchDashboardOverview(): Promise<ApiDashboardOverview> {
  return apiRequest<ApiDashboardOverview>("/dashboard/overview");
}

export function fetchDashboardReadiness(): Promise<ApiReadinessResponse> {
  return apiRequest<ApiReadinessResponse>("/dashboard/readiness");
}

export function fetchRecentActivity(limit = 20): Promise<ApiAuditEvent[]> {
  return apiRequest<ApiAuditEvent[]>(`/dashboard/activity?limit=${limit}`);
}

export function fetchNotifications(): Promise<ApiNotification[]> {
  return apiRequest<ApiNotification[]>("/notifications");
}

export function markNotificationRead(id: number): Promise<{ id: number; status: string }> {
  return apiRequest(`/notifications/${id}/read`, { method: "POST" });
}

export type ApiSearchResult = {
  kind: string;
  id: number;
  title: string;
  subtitle: string;
  page: PageId;
};

export type ApiSearchResponse = {
  query: string;
  term_id: number;
  results: ApiSearchResult[];
};

export function fetchGlobalSearch(query: string): Promise<ApiSearchResponse> {
  return apiRequest<ApiSearchResponse>(`/search?q=${encodeURIComponent(query)}`);
}
