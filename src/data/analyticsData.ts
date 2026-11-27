export type WorkloadBar = {
  name: string;
  units: number;
};

export type ChartPoint = readonly [x: number, y: number];

export const FACULTY_WORKLOAD_BARS: readonly WorkloadBar[] = [
  { name: "M. Santos", units: 18 },
  { name: "A. Reyes", units: 17 },
  { name: "L. Cruz", units: 15 },
  { name: "J. Ramos", units: 12 },
  { name: "P. Flores", units: 19 },
  { name: "C. Garcia", units: 16 },
];

export const HEATMAP_BASE_VALUES: readonly number[] = [62, 75, 84, 56, 71, 81];

export const OBJECTIVE_TRACE_POINTS =
  "40,24 100,48 160,68 220,72 280,96 340,102 400,121 460,127 520,141 580,142 640,151 700,158 760,159 820,166 880,170";

export const OBJECTIVE_TRACE_MARKERS: readonly ChartPoint[] = [
  [40, 24],
  [220, 72],
  [400, 121],
  [580, 142],
  [760, 159],
  [880, 170],
];
