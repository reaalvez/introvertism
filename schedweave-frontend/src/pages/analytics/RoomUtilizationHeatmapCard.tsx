import type { ApiRoomUtilizationAnalytics } from "@/api/operations";
import { Card } from "@/components/ui/Card";

type RoomUtilizationHeatmapCardProps = {
  roomUtil: ApiRoomUtilizationAnalytics | null;
};

export function RoomUtilizationHeatmapCard({
  roomUtil,
}: RoomUtilizationHeatmapCardProps) {
  const days = roomUtil?.days ?? [];
  const timeLabels = roomUtil?.time_labels ?? [];

  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Room utilization</h2>
          <p>
            Active room occupancy by weekday ({roomUtil?.active_rooms ?? 0}{" "}
            active rooms)
          </p>
        </div>
      </div>
      <div className="heatmap">
        {days.map((row) => (
          <div key={row.day}>
            <strong>{row.day.slice(0, 3)}</strong>
            {row.slots.map((percent, slotIndex) => (
              <span
                key={slotIndex}
                style={{ opacity: 0.22 + (percent / 100) * 0.78 }}
                title={`${row.day} ${timeLabels[slotIndex] ?? ""}: ${percent}%`}
              >
                {percent}
              </span>
            ))}
          </div>
        ))}
      </div>
      <div className="heat-legend">
        <span>Lower</span>
        <i />
        <i />
        <i />
        <i />
        <span>Higher</span>
      </div>
    </Card>
  );
}
