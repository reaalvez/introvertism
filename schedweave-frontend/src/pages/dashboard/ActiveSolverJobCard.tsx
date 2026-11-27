import { Activity, MoreHorizontal } from "lucide-react";
import type { ApiDashboardOverview } from "@/api/dashboard";
import { Card } from "@/components/ui/Card";

type ActiveSolverJobCardProps = {
  job: ApiDashboardOverview["active_solver_job"];
};

function formatSeconds(secs: number): string {
  const mins = Math.floor(secs / 60);
  const rem = Math.round(secs % 60);
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export function ActiveSolverJobCard({ job }: ActiveSolverJobCardProps) {
  const progress = job?.progress_percent ?? 0;

  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Latest solver job</h2>
          <p>{job ? `${job.run_code} · ${job.algorithm}` : "Loading solver status…"}</p>
        </div>
        <MoreHorizontal size={18} />
      </div>
      <div className="job-ring">
        <div>
          <strong>{job ? `${progress}%` : "—"}</strong>
          <span>{job?.stage_label ?? "Waiting"}</span>
        </div>
      </div>
      <div className="job-meta">
        <span>
          <small>Elapsed</small>
          <strong>{job ? formatSeconds(job.elapsed_seconds) : "—"}</strong>
        </span>
        <span>
          <small>Best penalty</small>
          <strong>{job ? Math.round(job.best_penalty).toLocaleString() : "—"}</strong>
        </span>
        <span>
          <small>Iteration</small>
          <strong>{job ? job.iteration : "—"}</strong>
        </span>
      </div>
      <div className="progress">
        <span style={{ width: `${progress}%` }} />
      </div>
      <div className="job-status">
        <Activity size={15} />
        <span>{job?.status_message ?? "No solver runs recorded yet."}</span>
      </div>
    </Card>
  );
}
