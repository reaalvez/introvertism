import { apiRequest } from "@/lib/apiClient";

export type ApiDepartment = {
  id: number;
  code: string;
  name: string;
  college: string;
};

export type ApiProgram = {
  id: number;
  department_id: number;
  code: string;
  name: string;
  degree_level: string;
  readiness_status: "Draft" | "Review" | "Ready";
  department_name: string;
  department_code: string;
  offerings_count: number;
  sections_count: number;
};

export type ApiCourse = {
  id: number;
  department_id: number | null;
  program_id: number | null;
  code: string;
  title: string;
  units: number;
  lecture_hours: number;
  lab_hours: number;
  required_room_type: string;
  program_code: string;
  department_code: string;
};

export type ApiSection = {
  id: number;
  term_id: number;
  program_id: number;
  name: string;
  year_level: number;
  expected_size: number;
  cohort_tags: string[];
  program_code: string;
  offerings_count: number;
  status_label: string;
};

export type ApiImportPreview = {
  batch_id: number;
  filename: string;
  file_sha256: string;
  total_rows: number;
  valid_rows: number;
  error_rows: number;
  row_errors: Record<string, unknown>[];
};

export type ApiOffering = {
  id: number;
  term_id: number;
  course_id: number;
  section_id: number;
  course_code: string;
  section_name: string;
  modality: "Onsite" | "Online" | "Hybrid";
  is_mandatory: boolean;
  meetings: {
    meeting_kind: "Lecture" | "Laboratory" | "Combined";
    weekly_count: number;
    duration_minutes: number;
    modality: "Onsite" | "Online" | "Hybrid";
  }[];
};

export function fetchDepartments(): Promise<ApiDepartment[]> {
  return apiRequest<ApiDepartment[]>("/catalog/departments");
}

export function fetchPrograms(): Promise<ApiProgram[]> {
  return apiRequest<ApiProgram[]>("/catalog/programs");
}

export function createProgram(payload: {
  department_id: number;
  code: string;
  name: string;
  degree_level?: string;
}): Promise<ApiProgram> {
  return apiRequest<ApiProgram>("/catalog/programs", { method: "POST", body: payload });
}

export function fetchCourses(): Promise<ApiCourse[]> {
  return apiRequest<ApiCourse[]>("/catalog/courses");
}

export function createCourse(payload: {
  department_id?: number | null;
  program_id?: number | null;
  code: string;
  title: string;
  units: number;
  lecture_hours: number;
  lab_hours: number;
  required_room_type: string;
}): Promise<ApiCourse> {
  return apiRequest<ApiCourse>("/catalog/courses", { method: "POST", body: payload });
}

export function updateCourse(
  courseId: number,
  payload: {
    title?: string;
    units?: number;
    lecture_hours?: number;
    lab_hours?: number;
    required_room_type?: string;
  },
): Promise<ApiCourse> {
  return apiRequest<ApiCourse>(`/catalog/courses/${courseId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function fetchSections(): Promise<ApiSection[]> {
  return apiRequest<ApiSection[]>("/catalog/sections");
}

export function createSection(payload: {
  term_id: number;
  program_id: number;
  name: string;
  year_level: number;
  expected_size: number;
}): Promise<ApiSection> {
  return apiRequest<ApiSection>("/catalog/sections", { method: "POST", body: payload });
}

export function fetchOfferings(): Promise<ApiOffering[]> {
  return apiRequest<ApiOffering[]>("/catalog/offerings");
}

export function createOffering(payload: {
  term_id: number;
  course_id: number;
  section_id: number;
  modality: "Onsite" | "Online" | "Hybrid";
  is_mandatory?: boolean;
  meetings: {
    meeting_kind: "Lecture" | "Laboratory" | "Combined";
    weekly_count: number;
    duration_minutes: number;
    modality: "Onsite" | "Online" | "Hybrid";
  }[];
}): Promise<ApiOffering> {
  return apiRequest<ApiOffering>("/catalog/offerings", { method: "POST", body: payload });
}

export function updateOffering(
  offeringId: number,
  payload: {
    modality?: "Onsite" | "Online" | "Hybrid";
    is_mandatory?: boolean;
    meetings?: {
      meeting_kind: "Lecture" | "Laboratory" | "Combined";
      weekly_count: number;
      duration_minutes: number;
      modality: "Onsite" | "Online" | "Hybrid";
      same_faculty_required?: boolean;
    }[];
  },
): Promise<ApiOffering> {
  return apiRequest<ApiOffering>(`/catalog/offerings/${offeringId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function previewCsvImport(file: File): Promise<ApiImportPreview> {
  const form = new FormData();
  form.append("file", file);
  return apiRequest<ApiImportPreview>("/imports/preview", { method: "POST", body: form });
}

export function commitCsvImport(batchId: number): Promise<{ message: string }> {
  return apiRequest<{ message: string }>("/imports/commit", {
    method: "POST",
    body: { batch_id: batchId, idempotency_key: `import-${batchId}-${Date.now()}` },
  });
}
