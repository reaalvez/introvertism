import { ChevronDown } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { CONFLICT_RULE_GROUPS } from "@/data/diagnosticsData";

type ConflictingRulesCardProps = {
  expandedIndex: number;
  onToggleIndex: (index: number) => void;
};

export function ConflictingRulesCard({
  expandedIndex,
  onToggleIndex,
}: ConflictingRulesCardProps) {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Conflicting rule groups</h2>
          <p>Core extracted from controlled assumption groups</p>
        </div>
      </div>
      {CONFLICT_RULE_GROUPS.map((group, index) => (
        <button
          className="core-row"
          onClick={() => onToggleIndex(index)}
          key={group.code}
        >
          <span className="rule-code hard">{group.code}</span>
          <span>
            <strong>{group.name}</strong>
            <small>{group.detail}</small>
            {expandedIndex === index && (
              <p>
                Evidence verified against input snapshot SNAP-2026-1-008 and
                policy POL-2026-1.4.
              </p>
            )}
          </span>
          <Badge tone="danger">{group.countLabel}</Badge>
          <ChevronDown size={16} />
        </button>
      ))}
    </Card>
  );
}
