import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { AnalyticsMetrics } from "@/pages/analytics/AnalyticsMetrics";
import { ObjectiveTraceCard } from "@/pages/analytics/ObjectiveTraceCard";
import { RoomUtilizationHeatmapCard } from "@/pages/analytics/RoomUtilizationHeatmapCard";
import { WorkloadDistributionCard } from "@/pages/analytics/WorkloadDistributionCard";

export function AnalyticsPage() {
  return (
    <>
      <PageHeader
        page="analytics"
        action={
          <Select>
            <option>Draft v8</option>
            <option>Published v7</option>
          </Select>
        }
      />
      <AnalyticsMetrics />
      <div className="analytics-grid">
        <WorkloadDistributionCard />
        <RoomUtilizationHeatmapCard />
        <ObjectiveTraceCard />
      </div>
    </>
  );
}
