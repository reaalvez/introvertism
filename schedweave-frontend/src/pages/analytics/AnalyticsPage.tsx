import { useEffect, useState } from "react";
import {
  fetchAnalyticsSummary,
  fetchObjectiveTraceAnalytics,
  fetchRoomUtilizationAnalytics,
  fetchWorkloadAnalytics,
  type ApiAnalyticsSummary,
  type ApiObjectiveTraceAnalytics,
  type ApiRoomUtilizationAnalytics,
  type ApiWorkloadAnalytics,
} from "@/api/operations";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { AnalyticsMetrics } from "@/pages/analytics/AnalyticsMetrics";
import { ObjectiveTraceCard } from "@/pages/analytics/ObjectiveTraceCard";
import { RoomUtilizationHeatmapCard } from "@/pages/analytics/RoomUtilizationHeatmapCard";
import { WorkloadDistributionCard } from "@/pages/analytics/WorkloadDistributionCard";

export function AnalyticsPage() {
  const [selectedVersionId, setSelectedVersionId] = useState<number | undefined>(
    undefined,
  );
  const [summary, setSummary] = useState<ApiAnalyticsSummary | null>(null);
  const [workload, setWorkload] = useState<ApiWorkloadAnalytics | null>(null);
  const [roomUtil, setRoomUtil] = useState<ApiRoomUtilizationAnalytics | null>(
    null,
  );
  const [trace, setTrace] = useState<ApiObjectiveTraceAnalytics | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchAnalyticsSummary(selectedVersionId),
      fetchWorkloadAnalytics(selectedVersionId),
      fetchRoomUtilizationAnalytics(selectedVersionId),
      fetchObjectiveTraceAnalytics(selectedVersionId),
    ])
      .then(([sum, wl, ru, tr]) => {
        if (cancelled) return;
        setSummary(sum);
        setWorkload(wl);
        setRoomUtil(ru);
        setTrace(tr);
        setError(null);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Failed to load analytics.");
      });
    return () => {
      cancelled = true;
    };
  }, [selectedVersionId]);

  return (
    <>
      <PageHeader
        page="analytics"
        action={
          <Select
            value={String(selectedVersionId ?? summary?.version_id ?? "")}
            onChange={(val) => setSelectedVersionId(Number(val))}
          >
            {(summary?.versions ?? []).map((v) => (
              <option key={v.id} value={v.id}>
                {v.state} v{v.revision} · #{v.id}
              </option>
            ))}
          </Select>
        }
      />
      {error && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Analytics</strong>
          <span>{error}</span>
        </div>
      )}
      <AnalyticsMetrics summary={summary} />
      <div className="analytics-grid">
        <WorkloadDistributionCard workload={workload} />
        <RoomUtilizationHeatmapCard roomUtil={roomUtil} />
        <ObjectiveTraceCard trace={trace} />
      </div>
    </>
  );
}
