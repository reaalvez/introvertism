import { ShieldCheck } from "lucide-react";
import type { ApiDisruptionCreated } from "@/api/operations";
import { Card } from "@/components/ui/Card";

type ImpactPreviewCardProps = {
  impact: ApiDisruptionCreated["impact"] | null;
  affectedTitles: readonly string[];
};

export function ImpactPreviewCard({
  impact,
  affectedTitles,
}: ImpactPreviewCardProps) {
  return (
    <Card>
      <h2>Impact preview</h2>
      <div className="impact-number">{impact ? impact.affected_events : "—"}</div>
      <p className="center">
        {impact
          ? "sessions directly affected"
          : "Declare a disruption to inspect impacted sessions"}
      </p>
      <div className="impact-list">
        <span>
          <strong>{impact?.affected_faculty ?? 0}</strong> faculty
        </span>
        <span>
          <strong>{impact?.affected_sections ?? 0}</strong> sections
        </span>
        <span>
          <strong>{impact?.affected_rooms ?? 0}</strong> rooms
        </span>
      </div>
      {affectedTitles.length > 0 && (
        <div style={{ margin: "10px 0", fontSize: "13px" }}>
          <strong>Affected:</strong> {affectedTitles.join(", ")}
        </div>
      )}
      <div className="inline-note">
        <ShieldCheck size={17} />
        <span>
          <strong>Published schedule remains authoritative</strong>
          <small>
            No changes apply until the candidate repair draft is reviewed and
            approved.
          </small>
        </span>
      </div>
    </Card>
  );
}
