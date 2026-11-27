import { apiRequest } from "@/lib/apiClient";
import type { PreferenceLevelOption } from "@/config/calendar";

export type ApiFaculty = {
  id: number;
  department_id: number;
  department_name: string;
  full_name: string;
  initials: string;
  employment_status: "FullTime" | "PartTime" | "Visiting" | "OnLeave";
  availability_status: "Available" | "Limited" | "Unavailable";
  max_units: number;
  deloading_units: number;
  specialization: string | null;
  max_consecutive_hours: number;
  assigned_units: number;
  availability_percent: number;
  qualified_course_ids: number[];
  qualified_course_codes: string[];
  course_hour_overrides: Record<number, { lecture_hours: number; lab_hours: number }>;
  available_slot_keys: string[];
  unavailable_slot_keys: string[];
};

export type ApiRoom = {
  id: number;
  code: string;
  room_type: string;
  capacity: number;
  building: string;
  features: string[];
  accessibility: string[];
  is_active: boolean;
  utilization_percent: number;
  closure_count: number;
  demand_status: string;
};

export type ApiPolicyRule = {
  rule_key: string;
  human_name: string;
  severity: "Hard" | "Soft";
  scope: string;
  detail: string;
  is_relaxable: boolean;
  is_enabled: boolean;
  weight: number | null;
};

export type ApiPolicy = {
  id: number;
  term_id: number;
  version_tag: string;
  description: string | null;
  preset_name: string;
  rules: ApiPolicyRule[];
  policy_hash: string;
  status: "Draft" | "Approved" | "Archived";
  effective_date: string | null;
  approved_at: string | null;
  approval_notes: string | null;
};

export function fetchFaculty(): Promise<ApiFaculty[]> {
  return apiRequest<ApiFaculty[]>("/faculty");
}

export function createFaculty(payload: {
  department_id: number;
  full_name: string;
  initials: string;
  employment_status?: "FullTime" | "PartTime" | "Visiting" | "OnLeave";
  max_units?: number;
}): Promise<ApiFaculty> {
  return apiRequest<ApiFaculty>("/faculty", { method: "POST", body: payload });
}

export function updateFacultyQualifications(
  facultyId: number,
  courseIds: number[],
): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/faculty/${facultyId}/qualifications`, {
    method: "PUT",
    body: courseIds,
  });
}

export function updateFacultyCourseHours(
  facultyId: number,
  payload: {
    max_consecutive_hours?: number;
    overrides: { course_id: number; lecture_hours: number; lab_hours: number }[];
  },
): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/faculty/${facultyId}/course-hours`, {
    method: "PUT",
    body: payload,
  });
}

export function updateFacultyPreferences(
  facultyId: number,
  slots: { day_index: number; start_time: string; level: PreferenceLevelOption }[],
): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/faculty/${facultyId}/preferences`, {
    method: "PUT",
    body: { slots },
  });
}

export function fetchRooms(): Promise<ApiRoom[]> {
  return apiRequest<ApiRoom[]>("/rooms");
}

export function createRoom(payload: {
  code: string;
  room_type: string;
  capacity: number;
  building: string;
  features: string[];
}): Promise<ApiRoom> {
  return apiRequest<ApiRoom>("/rooms", { method: "POST", body: payload });
}

export function addRoomClosure(
  roomId: number,
  payload: { reason_kind?: "Closure" | "Maintenance" | "InstitutionalEvent"; reason: string },
): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/rooms/${roomId}/unavailability`, {
    method: "POST",
    body: payload,
  });
}

export function fetchPolicies(): Promise<ApiPolicy[]> {
  return apiRequest<ApiPolicy[]>("/policies");
}

export function createPolicy(payload: {
  term_id?: number;
  version_tag: string;
  description?: string;
  preset_name?: string;
  rules: ApiPolicyRule[];
}): Promise<ApiPolicy> {
  return apiRequest<ApiPolicy>("/policies", { method: "POST", body: payload });
}

export function approvePolicy(policyId: number): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/policies/${policyId}/approve`, {
    method: "POST",
  });
}

export type ApiAdminChangeRequest = {
  id: number;
  faculty_id: number;
  faculty_name: string;
  faculty_initials: string;
  status: "Pending" | "Approved" | "Rejected";
  request_type: string;
  course_code: string;
  reason: string;
  review_notes: string;
  created_at: string;
};

export function fetchAdminChangeRequests(): Promise<ApiAdminChangeRequest[]> {
  return apiRequest<ApiAdminChangeRequest[]>("/faculty/requests");
}

export function reviewChangeRequest(
  requestId: number,
  status: "Approved" | "Rejected",
  reviewNotes?: string,
): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/faculty/requests/${requestId}/review`, {
    method: "POST",
    body: { status, review_notes: reviewNotes },
  });
}
