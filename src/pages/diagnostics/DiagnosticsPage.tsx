import { useState } from "react";
import { Download } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { CandidateRelaxationsCard } from "@/pages/diagnostics/CandidateRelaxationsCard";
import { ConflictingRulesCard } from "@/pages/diagnostics/ConflictingRulesCard";
import { DiagnosticBanner } from "@/pages/diagnostics/DiagnosticBanner";

export function DiagnosticsPage() {
  const [expandedIndex, setExpandedIndex] = useState(0);

  const handleToggleIndex = (index: number) => {
    setExpandedIndex((prev) => (prev === index ? -1 : index));
  };

  return (
    <>
      <PageHeader
        page="diagnostics"
        action={
          <Button variant="secondary" icon={<Download size={15} />}>
            Export report
          </Button>
        }
      />
      <DiagnosticBanner />
      <div className="diagnostic-layout">
        <ConflictingRulesCard
          expandedIndex={expandedIndex}
          onToggleIndex={handleToggleIndex}
        />
        <CandidateRelaxationsCard />
      </div>
    </>
  );
}
