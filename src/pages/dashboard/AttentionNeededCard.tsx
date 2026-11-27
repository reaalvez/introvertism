import { AlertTriangle, ChevronRight, CircleHelp, Clock3 } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import type { PageId } from "@/types/navigation";

type AttentionNeededCardProps = {
  onNavigate: (page: PageId) => void;
};

export function AttentionNeededCard({ onNavigate }: AttentionNeededCardProps) {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Attention needed</h2>
          <p>Items blocking publication</p>
        </div>
        <Badge tone="danger">3</Badge>
      </div>
      <div className="alerts">
        <button onClick={() => onNavigate("faculty")}>
          <span className="alert-icon amber">
            <AlertTriangle size={17} />
          </span>
          <span>
            <strong>2 unassigned offerings</strong>
            <small>No qualified faculty available</small>
          </span>
          <ChevronRight size={16} />
        </button>
        <button onClick={() => onNavigate("diagnostics")}>
          <span className="alert-icon red">
            <CircleHelp size={17} />
          </span>
          <span>
            <strong>Lab capacity warning</strong>
            <small>Wednesday 10:00–12:00</small>
          </span>
          <ChevronRight size={16} />
        </button>
        <button onClick={() => onNavigate("terms")}>
          <span className="alert-icon blue">
            <Clock3 size={17} />
          </span>
          <span>
            <strong>Review deadline</strong>
            <small>Closes in 2 days</small>
          </span>
          <ChevronRight size={16} />
        </button>
      </div>
    </Card>
  );
}
