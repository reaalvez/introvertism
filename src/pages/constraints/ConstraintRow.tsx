import { LockKeyhole } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import type { constraints } from "@/data/mockData";
import { cn } from "@/utils/cn";

type ConstraintItem = (typeof constraints)[number];

type ConstraintRowProps = {
  constraint: ConstraintItem;
  weight: number | undefined;
  onWeightChange: (code: string, weight: number) => void;
};

export function ConstraintRow({
  constraint,
  weight,
  onWeightChange,
}: ConstraintRowProps) {
  const isHard = constraint.type === "Hard";

  return (
    <div className="constraint-row">
      <span className={cn("rule-code", constraint.type.toLowerCase())}>
        {constraint.code}
      </span>
      <div>
        <strong>{constraint.name}</strong>
        <p>{constraint.detail}</p>
        <small>Scope: {constraint.scope}</small>
      </div>
      <Badge tone={isHard ? "danger" : "blue"}>{constraint.type}</Badge>
      {isHard ? (
        <span className="locked">
          <LockKeyhole size={14} /> Protected
        </span>
      ) : (
        <div className="weight">
          <span>
            Weight <strong>{weight}</strong>
          </span>
          <input
            aria-label={`${constraint.name} weight`}
            type="range"
            min="0"
            max="100"
            value={weight}
            onChange={(e) =>
              onWeightChange(constraint.code, Number(e.target.value))
            }
          />
        </div>
      )}
    </div>
  );
}
