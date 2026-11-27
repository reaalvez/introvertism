import type { ReactNode } from "react";
import { Card } from "@/components/ui/Card";
import { cn } from "@/utils/cn";

export type MetricTone = "blue" | "green" | "violet" | "gold";

type MetricCardProps = {
  label: string;
  value: string;
  delta: string;
  icon: ReactNode;
  tone?: MetricTone;
};

export function MetricCard({
  label,
  value,
  delta,
  icon,
  tone = "blue",
}: MetricCardProps) {
  return (
    <Card className="metric">
      <div className={cn("metric-icon", tone)}>{icon}</div>
      <div className="metric-copy">
        <span>{label}</span>
        <strong>{value}</strong>
        <small>{delta}</small>
      </div>
    </Card>
  );
}
