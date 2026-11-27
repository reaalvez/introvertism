import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { PageHeader } from "@/components/ui/PageHeader";
import { PortalPreferencesView } from "@/pages/portal/PortalPreferencesView";
import { PortalRequestsView } from "@/pages/portal/PortalRequestsView";
import { PortalScheduleView } from "@/pages/portal/PortalScheduleView";
import { PortalTabs, type PortalView } from "@/pages/portal/PortalTabs";
import { PortalWelcomeBanner } from "@/pages/portal/PortalWelcomeBanner";

export function FacultyPortalPage() {
  const [view, setView] = useState<PortalView>("schedule");

  return (
    <>
      <PageHeader
        page="portal"
        action={<Badge tone="success">Published v7</Badge>}
      />
      <PortalWelcomeBanner />
      <PortalTabs activeView={view} onSelectView={setView} />
      {view === "schedule" ? (
        <PortalScheduleView onEditPreferences={() => setView("preferences")} />
      ) : view === "preferences" ? (
        <PortalPreferencesView />
      ) : (
        <PortalRequestsView />
      )}
    </>
  );
}
