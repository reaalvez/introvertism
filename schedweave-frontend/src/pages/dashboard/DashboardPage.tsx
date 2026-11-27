import { Download, X } from "lucide-react";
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

  return (
    <>
      <PageHeader
        page="dashboard"
        action={
          <Button icon={<Download size={16} />} variant="secondary">
            Export summary
          </Button>
        }
      />
      <div className="notice">
        <span className="notice-dot" />
        <strong>Prototype dataset</strong>
        <span>
          All records and optimization outcomes shown are fictional and simulated.
        </span>
        <X size={16} />
      </div>
      <DashboardMetrics />
      <div className="dashboard-grid">
        <ReadinessCard
          canOpenWorkspace={canOpenWorkspace}
          onOpenWorkspace={() => onNavigate("workspace")}
        />
        <ActiveSolverJobCard />
        <RecentActivityCard />
        <AttentionNeededCard
          allowedPages={allowedPages}
          onNavigate={onNavigate}
        />
      </div>
    </>
  );
}
