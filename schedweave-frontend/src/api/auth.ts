import { apiRequest } from "@/lib/apiClient";
import type { Role } from "@/types/role";

export type ApiAuthUser = {
  user_id: number;
  email: string;
  display_name: string;
  avatar: string;
  role: Role;
  department_ids: number[];
  allowed_pages: string[];
};

export type ApiTokenResponse = {
  access_token: string;
  token_type: string;
  expires_in_seconds: number;
  user: ApiAuthUser;
};

export function loginWithPassword(
  email: string,
  password: string,
): Promise<ApiTokenResponse> {
  return apiRequest<ApiTokenResponse>("/auth/login", {
    method: "POST",
    body: { email, password },
    skipAuth: true,
  });
}

export function fetchCurrentUser(): Promise<ApiAuthUser> {
  return apiRequest<ApiAuthUser>("/auth/me");
}

export function logoutSession(): Promise<{ message: string }> {
  return apiRequest<{ message: string }>("/auth/logout", {
    method: "POST",
  });
}
