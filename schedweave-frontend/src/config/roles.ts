import { NAV_GROUPS } from "@/config/navigation";
import type { PageId } from "@/types/navigation";
import type { Role } from "@/types/role";

export const ROLES: readonly Role[] = [
  "Administrator",
  "Coordinator",
  "Faculty",
  "Researcher",
];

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
