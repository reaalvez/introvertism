import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { BENCHMARK_METHODS } from "@/data/benchmarksData";

type BenchmarkComparisonCardProps = {
  running: boolean;
};

export function BenchmarkComparisonCard({
  running,
}: BenchmarkComparisonCardProps) {
  return (
    <Card>
      <div className="experiment-head">
        <div>
          <Badge tone="blue">EXP-026</Badge>
          <h2>Matched algorithm comparison · Campus Pilot S1</h2>
          <p>
            30 seeded repetitions · 5 min budget · SNAP-2026-1-008 · identical
            policy and hardware
          </p>
        </div>
        <Badge tone={running ? "blue" : "success"}>
          {running ? "RUNNING 3/30" : "COMPLETE"}
        </Badge>
      </div>
      <DataTable
        headers={[
          "Method",
          "Feasibility rate",
          "Median penalty",
          "Median runtime",
          "Hard conflicts",
        ]}
        rows={BENCHMARK_METHODS.map((method) => [
          <div>
            <strong>{method.name}</strong>
            <small>{method.role}</small>
          </div>,
          method.feasibilityRate,
          method.medianPenalty,
          method.medianRuntime,
          <Badge tone={method.hardConflicts === "0" ? "success" : "danger"}>
            {method.hardConflicts}
          </Badge>,
        ])}
      />
    </Card>
  );
}
