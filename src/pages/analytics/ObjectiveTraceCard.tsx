import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import {
  OBJECTIVE_TRACE_MARKERS,
  OBJECTIVE_TRACE_POINTS,
} from "@/data/analyticsData";

export function ObjectiveTraceCard() {
  return (
    <Card className="span-2">
      <div className="card-head">
        <div>
          <h2>Objective improvement trace</h2>
          <p>Simulated best incumbent over elapsed time</p>
        </div>
        <Badge tone="warning">Simulated</Badge>
      </div>
      <svg
        className="line-chart"
        viewBox="0 0 900 190"
        role="img"
        aria-label="Objective penalty decreasing over time"
      >
        <path
          className="gridline"
          d="M40 30H880M40 75H880M40 120H880M40 165H880"
        />
        <polyline points={OBJECTIVE_TRACE_POINTS} />
        <g>
          {OBJECTIVE_TRACE_MARKERS.map(([cx, cy], index) => (
            <circle key={index} cx={cx} cy={cy} r="4" />
          ))}
        </g>
      </svg>
    </Card>
  );
}
