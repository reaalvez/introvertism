export type RepairDiffItem = {
  title: string;
  before: string;
  after: string;
  reason: string;
  kind: "Forced" | "Ripple";
};

export const REPAIR_STEPS: readonly string[] = [
  "Declare disruption",
  "Set protection scope",
  "Review repair diff",
  "Approve",
];

export const REPAIR_DIFF_ITEMS: readonly RepairDiffItem[] = [
  {
    title: "CS 214 · BSCS 2A",
    before: "Mon 10:00 · ICT Lab 2",
    after: "Mon 13:00 · ICT Lab 1",
    reason: "Room closure",
    kind: "Forced",
  },
  {
    title: "IT 213 · BSIT 2A",
    before: "Fri 10:00 · ICT Lab 2",
    after: "Fri 10:00 · ICT Lab 1",
    reason: "Room closure",
    kind: "Forced",
  },
  {
    title: "IT 325 · BSIT 3A",
    before: "Tue 09:00 · ICT Lab 1",
    after: "Tue 10:00 · ICT Lab 1",
    reason: "Make room for displaced lab",
    kind: "Ripple",
  },
];
