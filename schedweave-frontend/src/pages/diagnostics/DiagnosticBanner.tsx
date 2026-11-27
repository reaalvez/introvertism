import { AlertTriangle } from "lucide-react";
import type { ApiDiagnosticSummary } from "@/api/operations";
import { Badge } from "@/components/ui/Badge";

type DiagnosticBannerProps = {
  summary: ApiDiagnosticSummary | null;
};

export function DiagnosticBanner({ summary }: DiagnosticBannerProps) {
  return (
    <div className="diagnostic-banner">
      <span>
        <AlertTriangle size={22} />
      </span>
      <div>
        <Badge tone="danger">
          {summary?.diagnostic_status ?? "LOADING"}
        </Badge>
        <h2>{summary?.headline ?? "Loading diagnostic analysis…"}</h2>
        <p>
          {summary?.summary ??
            "Fetching encrypted infeasibility and capacity diagnostic records from PostgreSQL."}
        </p>
      </div>
      <div>
        <small>Diagnostic confidence</small>
        <strong>{summary?.confidence ?? "—"}</strong>
        <small>{summary?.confidence_note ?? ""}</small>
      </div>
    </div>
  );
}
