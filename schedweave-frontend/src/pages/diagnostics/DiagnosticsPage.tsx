import { useCallback, useEffect, useState } from "react";
import { Download, RefreshCw } from "lucide-react";
import {
  fetchDiagnosticSummary,
  runTermDiagnosis,
  type ApiDiagnosticSummary,
} from "@/api/operations";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { CandidateRelaxationsCard } from "@/pages/diagnostics/CandidateRelaxationsCard";
import { ConflictingRulesCard } from "@/pages/diagnostics/ConflictingRulesCard";
import { DiagnosticBanner } from "@/pages/diagnostics/DiagnosticBanner";

export function DiagnosticsPage() {
  const [summary, setSummary] = useState<ApiDiagnosticSummary | null>(null);
  const [expandedIndex, setExpandedIndex] = useState(0);
  const [running, setRunning] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    try {
      const data = await fetchDiagnosticSummary();
      setSummary(data);
    } catch (err) {
      setStatusMessage(
        err instanceof Error ? err.message : "Failed to load diagnostics.",
      );
    }
  }, []);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  const handleToggleIndex = (index: number) => {
    setExpandedIndex((prev) => (prev === index ? -1 : index));
  };

  const handleReRunDiagnosis = async () => {
    if (!summary) return;
    setRunning(true);
    setStatusMessage(null);
    try {
      const fresh = await runTermDiagnosis(summary.term_id);
      setSummary(fresh);
      setStatusMessage("Live pre-solve diagnostic analysis persisted to PostgreSQL.");
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Diagnosis failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleExportReport = () => {
    if (!summary) return;
    const blob = new Blob([JSON.stringify(summary, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `schedweave-diagnostics-term-${summary.term_id}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <>
      <PageHeader
        page="diagnostics"
        action={
          <>
            <Button
              variant="secondary"
              icon={<RefreshCw size={15} />}
              disabled={running || !summary}
              onClick={handleReRunDiagnosis}
            >
              {running ? "Diagnosing…" : "Run live precheck"}
            </Button>
            <Button
              variant="secondary"
              icon={<Download size={15} />}
              disabled={!summary}
              onClick={handleExportReport}
            >
              Export report
            </Button>
          </>
        }
      />
      {statusMessage && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Diagnostics</strong>
          <span>{statusMessage}</span>
        </div>
      )}
      <DiagnosticBanner summary={summary} />
      <div className="diagnostic-layout">
        <ConflictingRulesCard
          groups={summary?.conflict_rule_groups ?? []}
          snapshotCode={summary?.snapshot_code ?? ""}
          policyTag={summary?.policy_tag ?? ""}
          expandedIndex={expandedIndex}
          onToggleIndex={handleToggleIndex}
        />
        <CandidateRelaxationsCard
          relaxations={summary?.candidate_relaxations ?? []}
          onEvaluate={(title) =>
            setStatusMessage(
              `Queued administrative review note for relaxation: "${title}".`,
            )
          }
        />
      </div>
    </>
  );
}
