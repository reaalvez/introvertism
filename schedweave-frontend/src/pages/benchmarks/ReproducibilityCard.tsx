import { Download } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";

type ReproducibilityCardProps = {
  records: readonly { label: string; value: string }[];
  disabled: boolean;
  onExportCsv: () => void;
};

export function ReproducibilityCard({
  records,
  disabled,
  onExportCsv,
}: ReproducibilityCardProps) {
  return (
    <Card>
      <h2>Reproducibility record</h2>
      <div className="repro-list">
        {records.map((record) => (
          <span key={record.label}>
            <small>{record.label}</small>
            <code>{record.value}</code>
          </span>
        ))}
      </div>
      <Button
        variant="secondary"
        disabled={disabled}
        onClick={onExportCsv}
        icon={<Download size={15} />}
      >
        Export thesis CSV
      </Button>
    </Card>
  );
}
