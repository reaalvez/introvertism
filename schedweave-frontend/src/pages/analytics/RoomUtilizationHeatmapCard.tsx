import { Card } from "@/components/ui/Card";
import { HEATMAP_BASE_VALUES } from "@/data/analyticsData";
import { days } from "@/data/mockData";

export function RoomUtilizationHeatmapCard() {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Room utilization</h2>
          <p>Used compatible hours by weekday</p>
        </div>
      </div>
      <div className="heatmap">
        {days.map((day, dayIndex) => (
          <div key={day}>
            <strong>{day.slice(0, 3)}</strong>
            {HEATMAP_BASE_VALUES.map((value, slotIndex) => {
              const percent = Math.min(value + dayIndex * 3, 96);
              return (
                <span
                  key={slotIndex}
                  style={{ opacity: 0.25 + (value + dayIndex * 3) * 0.007 }}
                  title={`${percent}%`}
                >
                  {percent}
                </span>
              );
            })}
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
