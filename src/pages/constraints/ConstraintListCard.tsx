import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/Select";
import { constraints } from "@/data/mockData";
import { ConstraintRow } from "@/pages/constraints/ConstraintRow";

type ConstraintListCardProps = {
  weights: Record<string, number>;
  onWeightChange: (code: string, weight: number) => void;
};

export function ConstraintListCard({
  weights,
  onWeightChange,
}: ConstraintListCardProps) {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Constraint groups</h2>
          <p>Human-readable labels also appear in diagnostic explanations.</p>
        </div>
        <Select>
          <option>All constraints</option>
          <option>Hard</option>
          <option>Soft</option>
        </Select>
      </div>
      <div className="constraint-list">
        {constraints.map((constraint) => (
          <ConstraintRow
            key={constraint.code}
            constraint={constraint}
            weight={weights[constraint.code]}
            onWeightChange={onWeightChange}
          />
        ))}
      </div>
    </Card>
  );
}
