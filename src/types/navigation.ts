import type { LucideIcon } from "lucide-react";

export type PageId =
  | "dashboard"
  | "terms"
  | "catalog"
  | "faculty"
  | "rooms"
  | "constraints"
  | "generate"
  | "workspace"
  | "repair"
  | "diagnostics"
  | "analytics"
  | "benchmarks"
  | "portal";

export type NavItem = {
  id: PageId;
  label: string;
  icon: LucideIcon;
};

export type NavGroup = {
  section: string;
  items: readonly NavItem[];
};

export type PageMetadata = readonly [title: string, description: string];
