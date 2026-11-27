import type { PageId, PageMetadata } from "@/types/navigation";

export const PAGE_META: Record<PageId, PageMetadata> = {
  dashboard: [
    "Administrative dashboard",
    "Monitor schedule readiness, active jobs, and publication health.",
  ],
  terms: [
    "Academic term management",
    "Configure teaching windows, slot granularity, holidays, and term status.",
  ],
  catalog: [
    "Programs, courses & sections",
    "Maintain the academic structure and offering requirements for this term.",
  ],
  faculty: [
    "Faculty management",
    "Manage qualifications, teaching load, and availability constraints.",
  ],
  rooms: [
    "Room management",
    "Track room suitability, availability, capacity, and closures.",
  ],
  constraints: [
    "Constraint configuration center",
    "Version and tune the hard rules and soft preferences used by each run.",
  ],
  generate: [
    "Schedule generation console",
    "Configure a reproducible joint-model run and monitor its lifecycle.",
  ],
  workspace: [
    "Interactive timetable workspace",
    "Review, filter, and safely adjust a versioned schedule.",
  ],
  repair: [
    "Minimal-change repair center",
    "Resolve disruptions while preserving unaffected published classes.",
  ],
  diagnostics: [
    "Infeasibility explanation",
    "Review proof-aware conflict evidence and candidate relaxations.",
  ],
  analytics: [
    "Analytics & visualization",
    "Assess utilization, fairness, conflict density, and objective quality.",
  ],
  benchmarks: [
    "Algorithm benchmarking laboratory",
    "Compare matched methods with fixed instances, seeds, and compute budgets.",
  ],
  portal: [
    "Faculty portal",
    "Manage your availability and review your personal published timetable.",
  ],
};
