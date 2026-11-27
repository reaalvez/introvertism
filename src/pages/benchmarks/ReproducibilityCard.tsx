import { Download } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { REPRODUCIBILITY_RECORDS } from "@/data/benchmarksData";

export function ReproducibilityCard() {
  return (
    <Card>
      <h2>Reproducibility record</h2>
      <div className="repro-list">
        {REPRODUCIBILITY_RECORDS.map((record) => (
          <span key={record.label}>
            <small>{record.label}</small>
            <code>{record.value}</code>
          </span>
        ))}
      </div>
      <Button variant="secondary" icon={<Download size={15} />}>
        Export thesis CSV
      </Button>
    </Card>
  );
}
