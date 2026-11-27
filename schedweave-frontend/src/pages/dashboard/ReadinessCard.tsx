import { ArrowRight, Check } from "lucide-react";
import type { ApiReadinessResponse } from "@/api/dashboard";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { cn } from "@/utils/cn";

type ReadinessCardProps = {
  readiness: ApiReadinessResponse | null;
  canOpenWorkspace: boolean;
  onOpenWorkspace: () => void;
};

export function ReadinessCard({
  readiness,
  canOpenWorkspace,
  onOpenWorkspace,
}: ReadinessCardProps) {
  const steps = readiness?.steps ?? [];

  return (
    <Card className="span-2">
      <div className="card-head">
        <div>
          <h2>Schedule readiness</h2>
          <p>
            {readiness
              ? `${readiness.term_label} · ${readiness.semester}`
              : "Loading term readiness…"}
          </p>
        </div>
        <Badge
          tone={readiness?.version_state === "Published" ? "success" : "warning"}
        >
          {readiness?.version_badge ?? "Loading…"}
        </Badge>
      </div>
      <div className="readiness">
        {steps.map((step, index) => (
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
