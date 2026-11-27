import { LockKeyhole } from "lucide-react";
import type { ApiPolicyRule } from "@/api/resources";
import { Badge } from "@/components/ui/Badge";
import { cn } from "@/utils/cn";

type ConstraintRowProps = {
  rule: ApiPolicyRule;
  weight: number | undefined;
  onWeightChange: (code: string, weight: number) => void;
};

export function ConstraintRow({
  rule,
  weight,
  onWeightChange,
}: ConstraintRowProps) {
  const isHard = rule.severity === "Hard";
  const resolvedWeight = weight ?? rule.weight ?? 50;

  return (
    <div className="constraint-row">
      <span className={cn("rule-code", rule.severity.toLowerCase())}>
        {rule.rule_key}
      </span>
      <div>
        <strong>{rule.human_name}</strong>
        <p>{rule.detail}</p>
        <small>Scope: {rule.scope}</small>
      </div>
      <Badge tone={isHard ? "danger" : "blue"}>{rule.severity}</Badge>
      {isHard ? (
        <span className="locked">
          <LockKeyhole size={14} /> Protected
        </span>
      ) : (
        <div className="weight">
          <span>
            Weight <strong>{resolvedWeight}</strong>
          </span>
          <input
            aria-label={`${rule.human_name} weight`}
            type="range"
            min="0"
            max="100"
            value={resolvedWeight}
            onChange={(e) =>
              onWeightChange(rule.rule_key, Number(e.target.value))
            }
          />
        </div>
      )}
    </div>
  );
}
