import type { ApiObjectiveTraceAnalytics } from "@/api/operations";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type ObjectiveTraceCardProps = {
  trace: ApiObjectiveTraceAnalytics | null;
};

export function ObjectiveTraceCard({ trace }: ObjectiveTraceCardProps) {
  const points = trace?.objective_trace ?? [];
  const maxObj = Math.max(...points.map((p) => p.best_obj), 1);
  const minObj = Math.min(...points.map((p) => p.best_obj), maxObj);
  const span = Math.max(maxObj - minObj, 1);

  const coords: [number, number][] = points.map((p, idx) => {
    const x =
      points.length <= 1
        ? 460
        : Math.round(40 + (idx / (points.length - 1)) * 840);
    // Higher objective = top (y=24), lower objective = bottom (y=170)
    const y = Math.round(24 + ((maxObj - p.best_obj) / span) * 146);
    return [x, y];
  });

  const polylinePoints = coords.map(([x, y]) => `${x},${y}`).join(" ");

  return (
    <Card className="span-2">
      <div className="card-head">
        <div>
          <h2>Objective improvement trace</h2>
          <p>
            Persisted solver incumbent trajectory · Run {trace?.run_code ?? "—"}
          </p>
        </div>
        <Badge tone="success">{points.length} checkpoints</Badge>
      </div>
      <svg
        className="line-chart"
        viewBox="0 0 900 190"
        role="img"
        aria-label="Objective penalty decreasing over solver iterations"
      >
        <path
          className="gridline"
          d="M40 30H880M40 75H880M40 120H880M40 165H880"
        />
        {coords.length > 1 && <polyline points={polylinePoints} />}
        <g>
          {coords.map(([cx, cy], index) => (
            <circle key={index} cx={cx} cy={cy} r="4">
              <title>
                Iter {points[index].iteration}: {points[index].best_obj}
              </title>
            </circle>
          ))}
        </g>
      </svg>
    </Card>
  );
}
