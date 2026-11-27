import { useState } from "react";
import type { ApiPolicyRule } from "@/api/resources";
import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/Select";
import { ConstraintRow } from "@/pages/constraints/ConstraintRow";

type ConstraintListCardProps = {
  rules: readonly ApiPolicyRule[];
  weights: Record<string, number>;
  onWeightChange: (code: string, weight: number) => void;
};

export function ConstraintListCard({
  rules,
  weights,
  onWeightChange,
}: ConstraintListCardProps) {
  const [filter, setFilter] = useState("All constraints");
  const filtered = rules.filter(
    (r) => filter === "All constraints" || r.severity === filter,
  );

  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Constraint groups</h2>
          <p>Human-readable rules stored in PostgreSQL and referenced in diagnostics.</p>
        </div>
        <Select value={filter} onChange={setFilter}>
          <option value="All constraints">All constraints</option>
          <option value="Hard">Hard</option>
          <option value="Soft">Soft</option>
        </Select>
      </div>
      <div className="constraint-list">
        {filtered.map((rule) => (
          <ConstraintRow
            key={rule.rule_key}
            rule={rule}
            weight={weights[rule.rule_key]}
            onWeightChange={onWeightChange}
          />
        ))}
      </div>
    </Card>
  );
}
