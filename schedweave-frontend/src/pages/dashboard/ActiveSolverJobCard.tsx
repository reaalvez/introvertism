import { Activity, MoreHorizontal } from "lucide-react";
import { Card } from "@/components/ui/Card";

export function ActiveSolverJobCard() {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Active solver job</h2>
          <p>Simulated optimization</p>
        </div>
        <MoreHorizontal size={18} />
      </div>
      <div className="job-ring">
        <div>
          <strong>74%</strong>
          <span>ALNS refinement</span>
        </div>
      </div>
      <div className="job-meta">
        <span>
          <small>Elapsed</small>
          <strong>06:42</strong>
        </span>
        <span>
          <small>Best penalty</small>
          <strong>1,284</strong>
        </span>
        <span>
          <small>Iteration</small>
          <strong>312</strong>
        </span>
      </div>
      <div className="progress">
        <span style={{ width: "74%" }} />
      </div>
      <div className="job-status">
        <Activity size={15} />
        <span>Room bottleneck destroy improved incumbent by 1.7%</span>
      </div>
    </Card>
  );
}
