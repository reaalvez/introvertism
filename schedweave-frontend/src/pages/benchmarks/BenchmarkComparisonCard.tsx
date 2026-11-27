import type { ApiExperiment } from "@/api/operations";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { Select } from "@/components/ui/Select";

type BenchmarkComparisonCardProps = {
  experiments: readonly ApiExperiment[];
  experiment: ApiExperiment | null;
  running: boolean;
  onSelectExperiment: (id: number) => void;
};

export function BenchmarkComparisonCard({
  experiments,
  experiment,
  running,
  onSelectExperiment,
}: BenchmarkComparisonCardProps) {
  const methods = experiment?.methods ?? [];

  return (
    <Card>
      <div className="experiment-head">
        <div>
          <Badge tone="blue">{experiment?.code ?? "EXP"}</Badge>
          <h2>{experiment?.name ?? "Loading benchmark experiment…"}</h2>
          <p>
            {experiment
              ? `${experiment.seeds.length} paired seeds · ${experiment.time_limit_seconds}s budget · ${experiment.snapshot_code} · ${experiment.policy_tag}`
              : "Fetching encrypted benchmark results from PostgreSQL…"}
          </p>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          {experiments.length > 1 && (
            <Select
              value={String(experiment?.id ?? "")}
              onChange={(val) => onSelectExperiment(Number(val))}
            >
              {experiments.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.code} ({e.status})
                </option>
              ))}
            </Select>
          )}
          <Badge tone={running ? "blue" : "success"}>
            {running ? "RUNNING" : (experiment?.status.toUpperCase() ?? "READY")}
          </Badge>
        </div>
      </div>
      <DataTable
        headers={[
          "Method",
          "Feasibility rate",
          "Median penalty",
          "Median runtime",
          "Hard conflicts",
        ]}
        rows={methods.map((method) => [
          <div>
            <strong>{method.name}</strong>
            <small>
              {method.role} · {method.runs} runs
            </small>
          </div>,
          method.feasibility_rate,
          method.median_penalty,
          method.median_runtime,
          <Badge tone={method.hard_conflicts === "0" ? "success" : "danger"}>
            {method.hard_conflicts}
          </Badge>,
        ])}
      />
    </Card>
  );
}
