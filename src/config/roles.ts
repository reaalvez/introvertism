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

const ALL_PAGE_IDS: readonly PageId[] = NAV_GROUPS.flatMap((group) =>
  group.items.map((item) => item.id),
);

export function getAllowedPages(role: Role): readonly PageId[] {
  if (role === "Faculty") {
    return ["portal"];
  }
  if (role === "Researcher") {
    return ["dashboard", "analytics", "benchmarks"];
  }
  return ALL_PAGE_IDS;
}

export function getDefaultPageForRole(role: Role): PageId {
  return role === "Faculty" ? "portal" : "dashboard";
}
