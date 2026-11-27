import { NAV_GROUPS } from "@/config/navigation";
import type { PageId } from "@/types/navigation";
import type { Role } from "@/types/role";

export const ROLES: readonly Role[] = [
  "Administrator",
  "Coordinator",
  "Faculty",
  "Researcher",
];

export const ROLE_AVATARS: Record<Role, string> = {
  Administrator: "AS",
  Coordinator: "MR",
  Faculty: "MS",
  Researcher: "RE",
};

export const ROLE_DEFAULT_EMAILS: Record<Role, string> = {
  Administrator: "admin@prmsu.edu.ph",
  Coordinator: "coordinator@prmsu.edu.ph",
  Faculty: "msantos@prmsu.edu.ph",
  Researcher: "researcher@prmsu.edu.ph",
};

export const ROLE_DISPLAY_NAMES: Record<Role, string> = {
  Administrator: "Admin Scheduler",
  Coordinator: "Program Coordinator",
  Faculty: "Dr. Maria Santos",
  Researcher: "Benchmark Researcher",
};

const ALL_PAGE_IDS: readonly PageId[] = NAV_GROUPS.flatMap((group) =>
  group.items.map((item) => item.id),
);

const ALL_PAGE_ID_SET = new Set<string>(ALL_PAGE_IDS);

export function isValidRole(value: unknown): value is Role {
  return typeof value === "string" && ROLES.includes(value as Role);
}

export function isPageId(value: string): value is PageId {
  return ALL_PAGE_ID_SET.has(value);
}

export function getAllowedPages(role: Role): readonly PageId[] {
  if (role === "Faculty") {
    return ["portal"];
  }
  if (role === "Researcher") {
    return ["dashboard", "analytics", "benchmarks"];
  }
  return ALL_PAGE_IDS;
}

export function canAccessPage(role: Role, page: PageId): boolean {
  return getAllowedPages(role).includes(page);
}

export function getDefaultPageForRole(role: Role): PageId {
  return role === "Faculty" ? "portal" : "dashboard";
}
