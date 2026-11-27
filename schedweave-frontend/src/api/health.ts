import { apiRequest } from "@/lib/apiClient";

export type HealthStatus = {
  status: string;
  service: string;
  environment: string;
  timezone: string;
  encryption: string;
};

export type DatabaseHealthStatus = {
  status: string;
  database?: string | null;
  server_version?: string | null;
  detail?: string | null;
};

export function fetchHealth(): Promise<HealthStatus> {
  return apiRequest<HealthStatus>("/health", { skipAuth: true });
}

export function fetchDatabaseHealth(): Promise<DatabaseHealthStatus> {
  return apiRequest<DatabaseHealthStatus>("/health/db", { skipAuth: true });
}
