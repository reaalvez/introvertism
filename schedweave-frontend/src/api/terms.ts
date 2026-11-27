import { apiRequest } from "@/lib/apiClient";

export type ApiAcademicDay = {
  day_index: number;
  day_name: string;
  is_teaching_day: boolean;
  start_time: string;
  end_time: string;
  breaks: Record<string, string>[];
};

export type ApiTerm = {
  id: number;
  code: string;
  label: string;
  semester: string;
  timezone: string;
  start_date: string | null;
  end_date: string | null;
  slot_granularity_minutes: number;
  campus_start: string;
  campus_end: string;
  is_active: boolean;
  is_archived: boolean;
  official_version_id: number | null;
  revision: number;
  academic_days: ApiAcademicDay[];
  total_teaching_slots: number;
};

export type ApiTermInstance = {
  id: number;
  snapshot_code: string;
  term_id: number;
  policy_version_id: number;
  normalized_input_hash: string;
  offering_count: number;
  policy_tag: string;
  created_at: string;
};

export type CreateTermPayload = {
  code: string;
  label: string;
  semester: string;
  timezone?: string;
  start_date?: string | null;
  end_date?: string | null;
  slot_granularity_minutes?: number;
  campus_start?: string;
  campus_end?: string;
  is_active?: boolean;
};

export type UpdateTermPayload = {
  label?: string;
  semester?: string;
  timezone?: string;
  start_date?: string | null;
  end_date?: string | null;
  slot_granularity_minutes?: number;
  campus_start?: string;
  campus_end?: string;
  is_active?: boolean;
  teaching_day_indices?: number[];
};

export function fetchTerms(): Promise<ApiTerm[]> {
  return apiRequest<ApiTerm[]>("/terms");
}

export function createTerm(payload: CreateTermPayload): Promise<ApiTerm> {
  return apiRequest<ApiTerm>("/terms", { method: "POST", body: payload });
}

export function updateTerm(termId: number, payload: UpdateTermPayload): Promise<ApiTerm> {
  return apiRequest<ApiTerm>(`/terms/${termId}`, { method: "PUT", body: payload });
}

export function fetchTermInstances(termId: number): Promise<ApiTermInstance[]> {
  return apiRequest<ApiTermInstance[]>(`/terms/${termId}/instances`);
}

export function freezeTermInstance(termId: number): Promise<ApiTermInstance> {
  return apiRequest<ApiTermInstance>(`/terms/${termId}/instances`, { method: "POST" });
}
