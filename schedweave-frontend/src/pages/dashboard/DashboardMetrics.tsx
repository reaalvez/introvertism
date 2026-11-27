import { Building2, ClipboardCheck, ShieldCheck, Users } from "lucide-react";
import type { ApiDashboardOverview } from "@/api/dashboard";
import { MetricCard } from "@/components/ui/MetricCard";

type DashboardMetricsProps = {
  metrics: ApiDashboardOverview["metrics"] | null;
};

export function DashboardMetrics({ metrics }: DashboardMetricsProps) {
  return (
    <div className="metrics-grid">
      <MetricCard
        label="Schedule coverage"
        value={metrics ? `${metrics.coverage_percent}%` : "—"}
        delta={
          metrics
            ? `${metrics.placed_events} of ${metrics.total_offerings} offerings placed`
            : "Loading from database…"
        }
        icon={<ClipboardCheck />}
      />
      <MetricCard
        label="Hard conflicts"
        value={metrics ? String(metrics.hard_conflicts) : "—"}
        delta={
          metrics
            ? metrics.is_hard_validated
              ? "Independent validation passed"
              : "Awaiting validation"
            : "Loading…"
        }
        icon={<ShieldCheck />}
        tone="green"
      />
      <MetricCard
        label="Faculty assigned"
        value={
          metrics ? `${metrics.faculty_assigned} / ${metrics.faculty_total}` : "—"
        }
        delta={
          metrics
            ? `${metrics.faculty_total - metrics.faculty_assigned} unassigned reserve`
            : "Loading…"
        }
        icon={<Users />}
        tone="violet"
      />
      <MetricCard
        label="Room utilization"
        value={metrics ? `${metrics.room_utilization_percent}%` : "—"}
        delta={
          metrics
            ? `${metrics.active_rooms} of ${metrics.total_rooms} rooms active`
            : "Loading…"
        }
        icon={<Building2 />}
        tone="gold"
      />
    </div>
  );
}
