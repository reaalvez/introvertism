import { ArrowRight } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

export function ConstraintOverviewCards() {
  return (
    <div className="constraint-top">
      <Card>
        <small>ACTIVE PROFILE</small>
        <h2>Balanced academic quality</h2>
        <p>
          Prioritizes preference satisfaction and fairness while minimizing
          student and faculty gaps.
        </p>
        <div>
          <Badge tone="blue">6 hard rules</Badge>
          <Badge tone="violet">8 soft rules</Badge>
        </div>
      </Card>
      <Card>
        <small>POLICY SNAPSHOT</small>
        <h2>Immutable per solver run</h2>
        <p>
          Every generation run stores this exact policy version, values,
          approval, and effective date.
        </p>
        <button className="text-action">
          View version history <ArrowRight size={14} />
        </button>
      </Card>
    </div>
  );
}
