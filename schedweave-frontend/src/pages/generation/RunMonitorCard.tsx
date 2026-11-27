import { ShieldCheck } from "lucide-react";
import type { ApiRunMetric, ApiSolverRun } from "@/api/schedules";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/Select";

type RunMonitorCardProps = {
  runs: readonly ApiSolverRun[];
  activeRun: ApiSolverRun | null;
  metrics: readonly ApiRunMetric[];
  running: boolean;
  onSelectRun: (runId: number) => void;
};

function formatElapsed(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.round(seconds % 60);
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function RunMonitorCard({
  runs,
  activeRun,
  metrics,
  running,
  onSelectRun,
}: RunMonitorCardProps) {
  const isDone =
    !running &&
    (activeRun?.status === "FEASIBLE" || activeRun?.status === "OPTIMAL");
  const statusTone = running ? "blue" : isDone ? "success" : "neutral";
  const statusLabel = running ? "RUNNING" : (activeRun?.status ?? "IDLE");
  const progress = running ? 65 : isDone ? 100 : 0;

  const lastMetric = metrics[metrics.length - 1];
  const bestObjective = activeRun?.objective
    ? Math.round(activeRun.objective.total_weighted_penalty).toLocaleString()
    : lastMetric
      ? Math.round(lastMetric.best_obj).toLocaleString()
      : "—";

  const maxObj = Math.max(...metrics.map((m) => m.best_obj), 1);
  const minObj = Math.min(...metrics.map((m) => m.best_obj), maxObj);
  const objSpan = Math.max(maxObj - minObj, 1);

  return (
    <Card className="run-monitor">
      <div className="card-head">
        <div>
          <h2>{activeRun ? `Run ${activeRun.run_code}` : "Solver monitor"}</h2>
          <p>
            {activeRun
              ? `${activeRun.algorithm} · seed ${activeRun.seed}`
              : "No solver runs recorded yet"}
          </p>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          {runs.length > 1 && (
            <Select
              value={String(activeRun?.id ?? "")}
              onChange={(val) => onSelectRun(Number(val))}
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.run_code} ({r.status})
                </option>
              ))}
            </Select>
          )}
          <Badge tone={statusTone}>{statusLabel}</Badge>
        </div>
      </div>
      <div className="inline-note">
        <ShieldCheck size={16} />
        <span>
          <strong>Persisted solver telemetry</strong> — hashes{" "}
          <code>{activeRun?.input_hash.slice(0, 8) ?? "—"}</code> /{" "}
          <code>{activeRun?.policy_hash.slice(0, 8) ?? "—"}</code>
        </span>
      </div>
      <div className="run-stage">
        <div className="progress large">
          <span style={{ width: `${progress}%` }} />
        </div>
        <strong>{progress}%</strong>
        <p>
          {running
            ? "Optimizing schedule against PostgreSQL offerings and policy rules…"
            : lastMetric?.message ?? "Ready to run solver optimization."}
        </p>
      </div>
      <div className="run-stats">
        <span>
          <small>Best objective</small>
          <strong>{bestObjective}</strong>
        </span>
        <span>
          <small>Unassigned</small>
          <strong>{activeRun?.objective?.unassigned_count ?? 0}</strong>
        </span>
        <span>
          <small>Hard conflicts</small>
          <strong>{activeRun?.validated_hard_conflicts ?? 0}</strong>
        </span>
        <span>
          <small>Elapsed</small>
          <strong>
            {lastMetric ? formatElapsed(lastMetric.elapsed_seconds) : "00:00"}
          </strong>
        </span>
      </div>
      <div className="trace-chart">
        {metrics.slice(-12).map((m) => {
          const improvementHeight = Math.round(
            20 + ((maxObj - m.best_obj) / objSpan) * 75,
          );
          return (
            <i
              key={m.id}
              title={`Iter ${m.iteration}: ${m.best_obj}`}
              style={{ height: `${Math.min(100, improvementHeight)}%` }}
            />
          );
        })}
      </div>
      <div className="log-lines">
        {metrics.slice(-6).map((m) => (
          <span key={m.id}>
            <time>+{formatElapsed(m.elapsed_seconds)}</time> {m.message}
          </span>
        ))}
      </div>
    </Card>
  );
}
