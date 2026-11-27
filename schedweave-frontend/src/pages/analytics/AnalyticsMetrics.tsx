import { Activity, Building2, ClipboardCheck, Users } from "lucide-react";
import type { ApiAnalyticsSummary } from "@/api/operations";
import { MetricCard } from "@/components/ui/MetricCard";

type AnalyticsMetricsProps = {
  summary: ApiAnalyticsSummary | null;
};

export function AnalyticsMetrics({ summary }: AnalyticsMetricsProps) {
  return (
    <div className="metrics-grid">
      <MetricCard
        label="Coverage"
        value={summary ? `${summary.coverage_percent}%` : "—"}
        delta={
          summary
            ? `${summary.unassigned_count} unassigned · ${summary.placed_count} placed`
            : "Loading…"
        }
        icon={<ClipboardCheck />}
      />
      <MetricCard
        label="Mean faculty load"
        value={summary ? String(summary.mean_faculty_load) : "—"}
        delta={summary ? `MAD ${summary.mad_units} units` : "Loading…"}
        icon={<Users />}
        tone="violet"
      />
      <MetricCard
        label="Room utilization"
        value={summary ? `${summary.room_utilization_percent}%` : "—"}
        delta={
          summary
            ? `Peak ${summary.peak_day} · ${summary.peak_day_percent}%`
            : "Loading…"
        }
        icon={<Building2 />}
        tone="gold"
      />
      <MetricCard
        label="Soft penalty"
        value={summary ? Math.round(summary.soft_penalty).toLocaleString() : "—"}
        delta={summary ? `Run ${summary.solver_run_code}` : "Loading…"}
        icon={<Activity />}
        tone="green"
      />
    </div>
  );
}
