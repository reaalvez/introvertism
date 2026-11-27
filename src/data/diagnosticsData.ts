export type ConflictRuleGroup = {
  code: string;
  name: string;
  detail: string;
  countLabel: string;
};

export type CandidateRelaxation = {
  title: string;
  effect: string;
  impact: string;
};

export const CONFLICT_RULE_GROUPS: readonly ConflictRuleGroup[] = [
  {
    code: "H05",
    name: "Room suitability",
    detail:
      "14 required computer-lab hours exceed 12 compatible available hours during Mon–Wed.",
    countLabel: "4 offerings",
  },
  {
    code: "H07",
    name: "Permitted teaching windows",
    detail: "BSIT 2A is restricted to the 08:00–15:00 teaching window.",
    countLabel: "1 section",
  },
  {
    code: "H08",
    name: "Locked institutional events",
    detail: "Two compatible lab slots are blocked by fixed campus events.",
    countLabel: "2 locks",
  },
];

export const CANDIDATE_RELAXATIONS: readonly CandidateRelaxation[] = [
  {
    title: "Open ICT Lab 1 on Wednesday 15:00–17:00",
    effect: "Resolves estimated shortage",
    impact: "Low institutional impact",
  },
  {
    title: "Review one locked campus event",
    effect: "Releases 2 compatible lab-hours",
    impact: "Requires registrar approval",
  },
  {
    title: "Authorize Friday afternoon window",
    effect: "Adds 4 potential lab-hours",
    impact: "Affects BSIT 2A cohort",
  },
];
