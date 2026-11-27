import { AlertTriangle } from "lucide-react";
import { Badge } from "@/components/ui/Badge";

export function DiagnosticBanner() {
  return (
    <div className="diagnostic-banner">
      <span>
        <AlertTriangle size={22} />
      </span>
      <div>
        <Badge tone="danger">INFEASIBLE · PROVEN</Badge>
        <h2>Lab capacity conflict for BSIT second-year offerings</h2>
        <p>
          Under the exact policy snapshot and input model, the selected
          constraint groups cannot all hold simultaneously.
        </p>
      </div>
      <div>
        <small>Diagnostic confidence</small>
        <strong>High</strong>
        <small>Sufficient core · not necessarily minimal</small>
      </div>
    </div>
  );
}
