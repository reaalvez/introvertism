import { ArrowRight, Check } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { READINESS_STEPS } from "@/data/dashboardData";
import { cn } from "@/utils/cn";

type ReadinessCardProps = {
  canOpenWorkspace: boolean;
  onOpenWorkspace: () => void;
};

export function ReadinessCard({
  canOpenWorkspace,
  onOpenWorkspace,
}: ReadinessCardProps) {
  return (
    <Card className="span-2">
      <div className="card-head">
        <div>
          <h2>Schedule readiness</h2>
          <p>AY 2026–2027 · 1st Semester</p>
        </div>
        <Badge tone="warning">Draft v8</Badge>
      </div>
      <div className="readiness">
        {READINESS_STEPS.map((step, index) => (
          <div className="readiness-row" key={step.title}>
            <span className={cn("step-dot", step.completed && "done")}>
              {step.completed ? <Check size={14} /> : index + 1}
            </span>
            <div>
              <strong>{step.title}</strong>
              <small>{step.detail}</small>
            </div>
            {step.completed ? (
              <Badge tone="success">Complete</Badge>
            ) : (
              <Badge tone="neutral">Pending</Badge>
            )}
          </div>
        ))}
      </div>
      {canOpenWorkspace && (
        <button
          type="button"
          className="text-action"
          onClick={onOpenWorkspace}
        >
          Open review workspace <ArrowRight size={14} />
        </button>
      )}
    </Card>
  );
}
