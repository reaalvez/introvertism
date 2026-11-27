export type SimulationLogLine = {
  time: string;
  message: string;
};

export const SIMULATION_TRACE_BARS: readonly number[] = [
  22, 28, 37, 42, 55, 59, 67, 71, 74, 78, 82, 86,
];

export const SIMULATION_LOG_LINES: readonly SimulationLogLine[] = [
  { time: "14:08:12", message: "Input and policy hashes verified" },
  { time: "14:08:14", message: "Pre-solve sanity checks passed" },
  { time: "14:09:36", message: "Valid incumbent found · 0 hard conflicts" },
  { time: "14:13:08", message: "New global best · reward 5" },
];
