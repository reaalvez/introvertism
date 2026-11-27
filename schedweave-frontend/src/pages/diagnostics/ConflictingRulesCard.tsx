import { ChevronDown } from "lucide-react";
import type { ApiDiagnosticSummary } from "@/api/operations";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type ConflictingRulesCardProps = {
  groups: ApiDiagnosticSummary["conflict_rule_groups"];
  snapshotCode: string;
  policyTag: string;
  expandedIndex: number;
  onToggleIndex: (index: number) => void;
};

export function ConflictingRulesCard({
  groups,
  snapshotCode,
  policyTag,
  expandedIndex,
  onToggleIndex,
}: ConflictingRulesCardProps) {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Conflicting rule groups</h2>
          <p>Extracted from live term offerings, rooms, and policy rules</p>
        </div>
      </div>
      {groups.map((group, index) => (
        <button
          type="button"
          className="core-row"
          onClick={() => onToggleIndex(index)}
          key={`${group.rule_key}-${index}`}
        >
          <span className="rule-code hard">{group.rule_key}</span>
          <span>
            <strong>{group.human_name}</strong>
            <small>{group.detail}</small>
            {expandedIndex === index && (
              <p>
                Evidence ({group.evidence_kind}) verified against input snapshot{" "}
                {snapshotCode} and policy {policyTag}.
              </p>
            )}
          </span>
          <Badge tone="danger">{group.affected_count} affected</Badge>
          <ChevronDown size={16} />
        </button>
      ))}
    </Card>
  );
}
