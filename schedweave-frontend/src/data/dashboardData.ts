export type ReadinessStep = {
  title: string;
  detail: string;
  completed: boolean;
};

export type RecentActivity = {
  initials: string;
  actor: string;
  description: string;
  timestamp: string;
  category: string;
};

export const READINESS_STEPS: readonly ReadinessStep[] = [
  {
    title: "Master data validated",
    detail: "250 offerings, 44 faculty, 18 rooms",
    completed: true,
  },
  {
    title: "Policy snapshot approved",
    detail: "POL-2026-1.4 · approved by Office of the Dean",
    completed: true,
  },
  {
    title: "Joint schedule generated",
    detail: "FEASIBLE · simulated run SW-0842",
    completed: true,
  },
  {
    title: "Department review",
    detail: "3 of 4 departments approved",
    completed: false,
  },
  {
    title: "Official publication",
    detail: "Blocked until all reviews are complete",
    completed: false,
  },
];

export const RECENT_ACTIVITIES: readonly RecentActivity[] = [
  {
    initials: "MR",
    actor: "Maria Reyes",
    description: "Submitted BSIT schedule for department review",
    timestamp: "12 min ago",
    category: "Review",
  },
  {
    initials: "AS",
    actor: "Admin Santos",
    description: "Approved policy snapshot POL-2026-1.4",
    timestamp: "1 hr ago",
    category: "Policy",
  },
  {
    initials: "SW",
    actor: "SchedWeave",
    description: "Completed independent hard-constraint validation",
    timestamp: "2 hrs ago",
    category: "System",
  },
  {
    initials: "LC",
    actor: "Liza Cruz",
    description: "Updated faculty availability for Fridays",
    timestamp: "Yesterday",
    category: "Faculty",
  },
];
