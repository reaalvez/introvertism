import { ShieldCheck } from "lucide-react";
import { Card } from "@/components/ui/Card";

export function ImpactPreviewCard() {
  return (
    <Card>
      <h2>Impact preview</h2>
      <div className="impact-number">4</div>
      <p className="center">sessions directly affected</p>
      <div className="impact-list">
        <span>
          <strong>2</strong> faculty
        </span>
        <span>
          <strong>3</strong> sections
        </span>
        <span>
          <strong>1</strong> room
        </span>
      </div>
      <div className="inline-note">
        <ShieldCheck size={17} />
        <span>
          <strong>Published schedule remains authoritative</strong>
          <small>
            No changes apply until the repair is reviewed and approved.
          </small>
        </span>
      </div>
    </Card>
  );
}
