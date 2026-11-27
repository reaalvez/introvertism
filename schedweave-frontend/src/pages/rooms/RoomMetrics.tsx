import { Activity, Building2, Check } from "lucide-react";
import { MetricCard } from "@/components/ui/MetricCard";

export function RoomMetrics() {
  return (
    <div className="metrics-grid room-metrics">
      <MetricCard
        label="Total rooms"
        value="18"
        delta="15 teaching · 3 laboratories"
        icon={<Building2 />}
      />
      <MetricCard
        label="Available today"
        value="16"
        delta="2 planned closures"
        icon={<Check />}
        tone="green"
      />
      <MetricCard
        label="Peak utilization"
        value="91%"
        delta="ICT Lab 2 · Wednesday"
        icon={<Activity />}
        tone="gold"
      />
    </div>
  );
}
