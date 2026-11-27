import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { FACULTY_WORKLOAD_BARS } from "@/data/analyticsData";

export function WorkloadDistributionCard() {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Faculty workload distribution</h2>
          <p>Units by comparable full-time faculty cohort</p>
        </div>
        <Badge tone="neutral">Mean 16.2</Badge>
      </div>
      <div className="bar-chart">
        {FACULTY_WORKLOAD_BARS.map(({ name, units }) => (
          <div key={name}>
            <span>{name}</span>
            <i>
              <b style={{ width: `${(units / 21) * 100}%` }} />
            </i>
            <strong>{units}</strong>
          </div>
        ))}
      </div>
    </Card>
  );
}
