import { Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import {
  SIMULATION_LOG_LINES,
  SIMULATION_TRACE_BARS,
} from "@/data/generationData";
import { getSimulationStatusMessage } from "@/pages/generation/getSimulationStatusMessage";

type RunMonitorCardProps = {
  running: boolean;
  progress: number;
  done: boolean;
};

export function RunMonitorCard({
  running,
  progress,
  done,
}: RunMonitorCardProps) {
  const statusTone = done ? "success" : running ? "blue" : "neutral";
  const statusLabel = done ? "FEASIBLE" : running ? "RUNNING" : "QUEUED";
  const bestObjective = done
    ? "1,196"
    : running
      ? Math.round(2800 - progress * 15).toLocaleString()
      : "—";

  return (
    <Card className="run-monitor">
      <div className="card-head">
        <div>
          <h2>Run SW-0843</h2>
          <p>Joint CP-SAT + adaptive ALNS</p>
        </div>
        <Badge tone={statusTone}>{statusLabel}</Badge>
      </div>
      <div className="simulation-label">
        <Sparkles size={15} />
        <span>
          <strong>Simulated result</strong> — no optimization engine is
          connected.
        </span>
      </div>
      <div className="run-stage">
        <div className="progress large">
          <span style={{ width: `${progress}%` }} />
        </div>
        <strong>{progress}%</strong>
        <p>{getSimulationStatusMessage({ done, running, progress })}</p>
      </div>
      <div className="run-stats">
        <span>
          <small>Best objective</small>
          <strong>{bestObjective}</strong>
        </span>
        <span>
          <small>Unassigned</small>
          <strong>{progress > 50 ? "2" : "—"}</strong>
        </span>
        <span>
          <small>Hard conflicts</small>
          <strong>{progress > 70 ? "0" : "—"}</strong>
        </span>
        <span>
          <small>Elapsed</small>
          <strong>{running ? "06:42" : "00:00"}</strong>
        </span>
      </div>
      <div className="trace-chart">
        {SIMULATION_TRACE_BARS.map((height, index) => (
          <i key={index} style={{ height: `${Math.min(height, progress)}%` }} />
        ))}
      </div>
      <div className="log-lines">
        {SIMULATION_LOG_LINES.map((line) => (
          <span key={line.time}>
            <time>{line.time}</time> {line.message}
          </span>
        ))}
      </div>
    </Card>
  );
}
