import { useState } from "react";
import { Save } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { INITIAL_SOFT_WEIGHTS } from "@/data/constraintsData";
import { ConstraintListCard } from "@/pages/constraints/ConstraintListCard";
import { ConstraintOverviewCards } from "@/pages/constraints/ConstraintOverviewCards";

export function ConstraintsPage() {
  const [weights, setWeights] = useState<Record<string, number>>(
    INITIAL_SOFT_WEIGHTS,
  );

  const handleWeightChange = (code: string, weight: number) => {
    setWeights((prev) => ({ ...prev, [code]: weight }));
  };

  return (
    <>
      <PageHeader
        page="constraints"
        action={
          <>
            <Badge tone="success">POL-2026-1.4 · Approved</Badge>
            <Button icon={<Save size={15} />}>Save new version</Button>
          </>
        }
      />
      <ConstraintOverviewCards />
      <ConstraintListCard
        weights={weights}
        onWeightChange={handleWeightChange}
      />
    </>
  );
}
