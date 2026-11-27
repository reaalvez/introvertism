import { Building2, ClipboardCheck, ShieldCheck, Users } from "lucide-react";
import { MetricCard } from "@/components/ui/MetricCard";

export function DashboardMetrics() {
  return (
    <div className="metrics-grid">
      <MetricCard
        label="Schedule coverage"
        value="98.4%"
        delta="246 of 250 meetings placed"
        icon={<ClipboardCheck />}
      />
      <MetricCard
        label="Hard conflicts"
        value="0"
        delta="Independent validation passed"
        icon={<ShieldCheck />}
        tone="green"
      />
      <MetricCard
        label="Faculty assigned"
        value="42 / 44"
        delta="2 qualification gaps"
        icon={<Users />}
        tone="violet"
      />
      <MetricCard
        label="Room utilization"
        value="76.2%"
        delta="+4.8% vs. previous draft"
        icon={<Building2 />}
        tone="gold"
      />
    </div>
  );
}
