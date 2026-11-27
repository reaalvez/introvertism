import { apiRequest } from "@/lib/apiClient";

export type ApiTerm = {
  id: number;
  code: string;
  label: string;
  semester: string;
  timezone: string;
  start_date: string | null;
  end_date: string | null;
  slot_granularity_minutes: number;
  is_active: boolean;
  is_archived: boolean;
  official_version_id: number | null;
  revision: number;
};

export function fetchTerms(): Promise<ApiTerm[]> {
  return apiRequest<ApiTerm[]>("/terms");
}
