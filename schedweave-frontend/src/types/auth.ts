import type { Role } from "@/types/role";

export type AuthUser = {
  userId?: number;
  email: string;
  role: Role;
  displayName: string;
  avatar: string;
};

export type LoginCredentials = {
  email: string;
  password: string;
  role?: Role;
};
