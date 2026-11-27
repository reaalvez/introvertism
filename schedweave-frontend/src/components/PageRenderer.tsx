import { canAccessPage } from "@/config/roles";
import { AnalyticsPage } from "@/pages/analytics/AnalyticsPage";
import { BenchmarksPage } from "@/pages/benchmarks/BenchmarksPage";
import { CatalogPage } from "@/pages/catalog/CatalogPage";
import { ConstraintsPage } from "@/pages/constraints/ConstraintsPage";
import { DashboardPage } from "@/pages/dashboard/DashboardPage";
import { DiagnosticsPage } from "@/pages/diagnostics/DiagnosticsPage";
import { FacultyPage } from "@/pages/faculty/FacultyPage";
import { GenerationPage } from "@/pages/generation/GenerationPage";
import { FacultyPortalPage } from "@/pages/portal/FacultyPortalPage";
import { RepairPage } from "@/pages/repair/RepairPage";
import { RoomsPage } from "@/pages/rooms/RoomsPage";
import { TermsPage } from "@/pages/terms/TermsPage";
import { WorkspacePage } from "@/pages/workspace/WorkspacePage";
import type { PageId } from "@/types/navigation";
import type { Role } from "@/types/role";

type PageRendererProps = {
  page: PageId;
  role: Role;
  allowedPages: readonly PageId[];
  onNavigate: (page: PageId) => void;
};

export function PageRenderer({
  page,
  role,
  allowedPages,
  onNavigate,
}: PageRendererProps) {
  if (!canAccessPage(role, page)) {
    return null;
  }

  switch (page) {
    case "dashboard":
      return (
        <DashboardPage allowedPages={allowedPages} onNavigate={onNavigate} />
      );
    case "terms":
      return <TermsPage />;
    case "catalog":
      return <CatalogPage />;
    case "faculty":
      return <FacultyPage />;
    case "rooms":
      return <RoomsPage />;
    case "constraints":
      return <ConstraintsPage />;
    case "generate":
      return <GenerationPage />;
    case "workspace":
      return <WorkspacePage />;
    case "repair":
      return <RepairPage />;
    case "diagnostics":
      return <DiagnosticsPage />;
    case "analytics":
      return <AnalyticsPage />;
    case "benchmarks":
      return <BenchmarksPage />;
    case "portal":
      return <FacultyPortalPage />;
  }
}
