import { Activity, Building2, ClipboardCheck, Users } from "lucide-react";
import { MetricCard } from "@/components/ui/MetricCard";

export function AnalyticsMetrics() {
  return (
    <div className="metrics-grid">
      <MetricCard
        label="Coverage"
        value="98.4%"
        delta="4 unassigned meetings"
        icon={<ClipboardCheck />}
      />
      <MetricCard
        label="Mean faculty load"
        value="16.2"
        delta="MAD 1.8 units"
        icon={<Users />}
        tone="violet"
      />
      <MetricCard
        label="Room utilization"
        value="76.2%"
        delta="Peak Wednesday · 82%"
        icon={<Building2 />}
        tone="gold"
      />
      <MetricCard
        label="Soft penalty"
        value="1,284"
        delta="−12.6% from v7"
        icon={<Activity />}
        tone="green"
      />
    </div>
  );
}
