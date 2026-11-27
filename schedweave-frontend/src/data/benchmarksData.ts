export type BenchmarkMethod = {
  name: string;
  role: string;
  feasibilityRate: string;
  medianPenalty: string;
  medianRuntime: string;
  hardConflicts: string;
};

export type ReproducibilityRecord = {
  label: string;
  value: string;
};

export const BENCHMARK_METHODS: readonly BenchmarkMethod[] = [
  {
    name: "Joint CP-SAT + adaptive ALNS",
    role: "Proposed condition D",
    feasibilityRate: "98.4%",
    medianPenalty: "1,284",
    medianRuntime: "06:42",
    hardConflicts: "0",
  },
  {
    name: "Joint CP-SAT only",
    role: "Required baseline",
    feasibilityRate: "98.0%",
    medianPenalty: "1,472",
    medianRuntime: "05:00",
    hardConflicts: "0",
  },
  {
    name: "Phased CP-SAT baseline",
    role: "Required baseline",
    feasibilityRate: "94.8%",
    medianPenalty: "1,986",
    medianRuntime: "05:00",
    hardConflicts: "0",
  },
  {
    name: "Plain genetic algorithm",
    role: "Required baseline",
    feasibilityRate: "91.6%",
    medianPenalty: "2,341",
    medianRuntime: "05:00",
    hardConflicts: "2",
  },
  {
    name: "Recorded manual schedule",
    role: "Descriptive reference",
    feasibilityRate: "96.0%",
    medianPenalty: "—",
    medianRuntime: "Descriptive",
    hardConflicts: "3",
  },
];

export const REPRODUCIBILITY_RECORDS: readonly ReproducibilityRecord[] = [
  { label: "Input hash", value: "f8a2…c91d" },
  { label: "Policy hash", value: "4e17…98bc" },
  { label: "Model version", value: "joint-v0.8.2" },
  { label: "Compute profile", value: "8 vCPU · 16 GB" },
];
