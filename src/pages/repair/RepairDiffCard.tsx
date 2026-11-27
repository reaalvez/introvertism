import { ArrowRight, Check, LockKeyhole, ShieldCheck, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { REPAIR_DIFF_ITEMS } from "@/data/repairData";

type RepairDiffCardProps = {
  isApproved: boolean;
  onDiscard: () => void;
  onApprove: () => void;
};

export function RepairDiffCard({
  isApproved,
  onDiscard,
  onApprove,
}: RepairDiffCardProps) {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Proposed minimal-change diff</h2>
          <p>
            4 forced changes · 2 discretionary ripple changes · 244 events
            preserved
          </p>
        </div>
        <Badge tone="success">FEASIBLE</Badge>
      </div>
      <div className="simulation-label">
        <Sparkles size={15} />
        <span>
          This is a simulated repair proposal, not an actual solver result.
        </span>
      </div>
      <div className="diff-list">
        {REPAIR_DIFF_ITEMS.map((item) => (
          <div className="diff-row" key={item.title}>
            <div>
              <strong>{item.title}</strong>
              <Badge tone={item.kind === "Forced" ? "danger" : "warning"}>
                {item.kind}
              </Badge>
            </div>
            <span>
              <small>Before</small>
              {item.before}
            </span>
            <ArrowRight size={17} />
            <span>
              <small>After</small>
              {item.after}
            </span>
            <span>
              <small>Reason</small>
              {item.reason}
            </span>
            <button className="icon-btn">
              <LockKeyhole size={16} />
            </button>
          </div>
        ))}
      </div>
      <div className="approval-bar">
        <span>
          <ShieldCheck size={18} />
          <span>
            <strong>Hard validation passed</strong>
            <small>0 room, faculty, or section conflicts</small>
          </span>
        </span>
        <div>
          <Button variant="secondary" onClick={onDiscard}>
            Discard
          </Button>
          <Button onClick={onApprove} icon={<Check size={15} />}>
            {isApproved ? "Approved" : "Approve repair draft"}
          </Button>
        </div>
      </div>
    </Card>
  );
}
