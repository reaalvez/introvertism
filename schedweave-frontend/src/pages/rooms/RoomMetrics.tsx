import { Activity, Building2, Check } from "lucide-react";
import type { ApiRoom } from "@/api/resources";
import { MetricCard } from "@/components/ui/MetricCard";

type RoomMetricsProps = {
  rooms: readonly ApiRoom[];
};

export function RoomMetrics({ rooms }: RoomMetricsProps) {
  const totalRooms = rooms.length;
  const labs = rooms.filter((r) =>
    r.room_type.toLowerCase().includes("lab"),
  ).length;
  const closures = rooms.reduce((sum, r) => sum + r.closure_count, 0);
  const available = rooms.filter((r) => r.is_active && r.closure_count === 0).length;
  const peakRoom = rooms.reduce<ApiRoom | null>(
    (best, r) => (!best || r.utilization_percent > best.utilization_percent ? r : best),
    null,
  );

  return (
    <div className="metrics-grid room-metrics">
      <MetricCard
        label="Total rooms"
        value={String(totalRooms)}
        delta={`${totalRooms - labs} lecture/flexible · ${labs} laboratories`}
        icon={<Building2 />}
      />
      <MetricCard
        label="Available without closures"
        value={String(available)}
        delta={`${closures} planned closure${closures === 1 ? "" : "s"}`}
        icon={<Check />}
        tone="green"
      />
      <MetricCard
        label="Peak utilization"
        value={peakRoom ? `${peakRoom.utilization_percent}%` : "0%"}
        delta={peakRoom ? `${peakRoom.code} · ${peakRoom.building}` : "No room data"}
        icon={<Activity />}
        tone="gold"
      />
    </div>
  );
}
