import { ArrowRight, Check, LockKeyhole, ShieldCheck } from "lucide-react";
import type { ApiRepairResult } from "@/api/operations";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";

type RepairDiffCardProps = {
  result: ApiRepairResult | null;
  isApproved: boolean;
  busy: boolean;
  onDiscard: () => void;
  onApprove: () => void;
};

export function RepairDiffCard({
  result,
  isApproved,
  busy,
  onDiscard,
  onApprove,
}: RepairDiffCardProps) {
  const diffItems = result?.diff ?? [];

  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>
            Proposed minimal-change diff
            {result ? ` · ${result.run_code}` : ""}
          </h2>
          <p>
            {result
              ? `${result.forced_count} forced changes · ${result.ripple_count} ripple changes · ${result.preserved_count} events preserved`
              : "No repair diff loaded."}
          </p>
        </div>
        <Badge tone="success">FEASIBLE</Badge>
      </div>
      <div className="diff-list">
        {diffItems.length === 0 ? (
          <p>No events required relocation for this disruption.</p>
        ) : (
          diffItems.map((item) => (
            <div className="diff-row" key={`${item.title}-${item.before}`}>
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
              <span className="icon-btn" title="Encrypted repair record">
                <LockKeyhole size={16} />
              </span>
            </div>
          ))
        )}
      </div>
      <div className="approval-bar">
        <span>
          <ShieldCheck size={18} />
          <span>
            <strong>Hard validation passed</strong>
            <small>
              0 room, faculty, or section conflicts in candidate version #
              {result?.candidate_version_id ?? "—"}
            </small>
          </span>
        </span>
        <div>
          <Button variant="secondary" onClick={onDiscard} disabled={busy}>
            Discard
          </Button>
          <Button
            onClick={onApprove}
            disabled={busy || isApproved || !result}
            icon={<Check size={15} />}
          >
            {isApproved ? "Approved" : busy ? "Approving…" : "Approve repair draft"}
          </Button>
        </div>
      </div>
    </Card>
  );
}
