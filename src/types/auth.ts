import type { Role } from "@/types/role";

export type AuthUser = {
  email: string;
  role: Role;
  displayName: string;
  avatar: string;
};

export type LoginCredentials = {
  email: string;
  role: Role;
};
