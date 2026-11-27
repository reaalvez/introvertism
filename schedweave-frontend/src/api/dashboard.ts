import { apiRequest } from "@/lib/apiClient";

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

export function fetchRecentActivity(): Promise<ApiAuditEvent[]> {
  return apiRequest<ApiAuditEvent[]>("/dashboard/activity");
}
