import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import {
  fetchDashboardOverview,
  fetchDashboardReadiness,
  type ApiDashboardOverview,
  type ApiReadinessResponse,
} from "@/api/dashboard";
import { downloadScheduleXlsx } from "@/api/schedules";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { ActiveSolverJobCard } from "@/pages/dashboard/ActiveSolverJobCard";
import { AttentionNeededCard } from "@/pages/dashboard/AttentionNeededCard";
import { DashboardMetrics } from "@/pages/dashboard/DashboardMetrics";
import { ReadinessCard } from "@/pages/dashboard/ReadinessCard";
import { RecentActivityCard } from "@/pages/dashboard/RecentActivityCard";
import type { PageId } from "@/types/navigation";

type DashboardPageProps = {
  allowedPages: readonly PageId[];
  onNavigate: (page: PageId) => void;
};

export function DashboardPage({
  allowedPages,
  onNavigate,
}: DashboardPageProps) {
  const canOpenWorkspace = allowedPages.includes("workspace");
  const [overview, setOverview] = useState<ApiDashboardOverview | null>(null);
  const [readiness, setReadiness] = useState<ApiReadinessResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchDashboardOverview(), fetchDashboardReadiness()])
      .then(([ov, rd]) => {
        if (cancelled) return;
        setOverview(ov);
        setReadiness(rd);
        setError(null);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Failed to load dashboard.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleExport = async () => {
    if (!overview?.version_id) return;
    setExporting(true);
    try {
      await downloadScheduleXlsx(overview.version_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed.");
    } finally {
      setExporting(false);
    }
  };

  return (
    <>
      <PageHeader
        page="dashboard"
        action={
          <Button
            icon={<Download size={16} />}
            variant="secondary"
            disabled={!overview?.version_id || exporting}
            onClick={handleExport}
          >
            {exporting ? "Exporting…" : "Export summary"}
          </Button>
        }
      />
      {error && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Backend error</strong>
          <span>{error}</span>
        </div>
      )}
      <DashboardMetrics metrics={overview?.metrics ?? null} />
      <div className="dashboard-grid">
        <ReadinessCard
          readiness={readiness}
          canOpenWorkspace={canOpenWorkspace}
          onOpenWorkspace={() => onNavigate("workspace")}
        />
        <ActiveSolverJobCard job={overview?.active_solver_job ?? null} />
        <RecentActivityCard />
        <AttentionNeededCard
          items={overview?.attention_items ?? []}
          allowedPages={allowedPages}
          onNavigate={onNavigate}
        />
      </div>
    </>
  );
}
