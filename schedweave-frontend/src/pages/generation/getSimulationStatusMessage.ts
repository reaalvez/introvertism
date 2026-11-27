type SimulationStatusParams = {
  done: boolean;
  running: boolean;
  progress: number;
};

export function getSimulationStatusMessage({
  done,
  running,
  progress,
}: SimulationStatusParams): string {
  if (done) {
    return "Validated incumbent ready for review";
  }
  if (!running) {
    return "Waiting to begin";
  }
  if (progress < 28) {
    return "Building coordinated time, room, and faculty model…";
  }
  if (progress < 65) {
    return "Searching for first feasible incumbent…";
  }
  return "Adaptive neighborhood refinement…";
}
