import type { ApiWorkloadAnalytics } from "@/api/operations";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type WorkloadDistributionCardProps = {
  workload: ApiWorkloadAnalytics | null;
};

export function WorkloadDistributionCard({
  workload,
}: WorkloadDistributionCardProps) {
  const faculty = workload?.faculty ?? [];

  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Faculty workload distribution</h2>
          <p>
            Units assigned per faculty · Gini {workload?.gini ?? 0} · MAD{" "}
            {workload?.mad_units ?? 0}
          </p>
        </div>
        <Badge tone="neutral">Mean {workload?.mean_units ?? 0}</Badge>
      </div>
      <div className="bar-chart">
        {faculty.map((item) => {
          const widthPct = Math.min(
            100,
            Math.round((item.units / Math.max(item.max_units, 1)) * 100),
          );
          return (
            <div key={item.faculty_id}>
              <span>{item.name}</span>
              <i>
                <b style={{ width: `${widthPct}%` }} />
              </i>
              <strong>{item.units}</strong>
            </div>
          );
        })}
      </div>
    </Card>
  );
}
