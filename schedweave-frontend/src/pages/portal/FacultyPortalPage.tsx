import { useCallback, useEffect, useState } from "react";
import {
  fetchPortalSchedule,
  type ApiPortalSchedule,
} from "@/api/operations";
import { Badge } from "@/components/ui/Badge";
import { PageHeader } from "@/components/ui/PageHeader";
import { PortalPreferencesView } from "@/pages/portal/PortalPreferencesView";
import { PortalRequestsView } from "@/pages/portal/PortalRequestsView";
import { PortalScheduleView } from "@/pages/portal/PortalScheduleView";
import { PortalTabs, type PortalView } from "@/pages/portal/PortalTabs";
import { PortalWelcomeBanner } from "@/pages/portal/PortalWelcomeBanner";

export function FacultyPortalPage() {
  const [view, setView] = useState<PortalView>("schedule");
  const [schedule, setSchedule] = useState<ApiPortalSchedule | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadSchedule = useCallback(async () => {
    try {
      const data = await fetchPortalSchedule();
      setSchedule(data);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load faculty portal.",
      );
    }
  }, []);

  useEffect(() => {
    void loadSchedule();
  }, [loadSchedule]);

  return (
    <>
      <PageHeader
        page="portal"
        action={
          <Badge tone="success">
            {schedule?.version_badge ?? "Loading…"}
          </Badge>
        }
      />
      {error && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Faculty Portal</strong>
          <span>{error}</span>
        </div>
      )}
      <PortalWelcomeBanner profile={schedule?.profile ?? null} />
      <PortalTabs activeView={view} onSelectView={setView} />
      {view === "schedule" ? (
        <PortalScheduleView
          schedule={schedule}
          onEditPreferences={() => setView("preferences")}
        />
      ) : view === "preferences" ? (
        <PortalPreferencesView onSaved={loadSchedule} />
      ) : (
        <PortalRequestsView termId={schedule?.term_id} />
      )}
    </>
  );
}
