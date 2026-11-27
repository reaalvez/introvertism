import { Play, Settings2 } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/Select";

type RunConfigCardProps = {
  running: boolean;
  onStart: () => void;
};

export function RunConfigCard({ running, onStart }: RunConfigCardProps) {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Run configuration</h2>
          <p>Create a reproducible optimization job</p>
        </div>
        <Settings2 size={18} />
      </div>
      <div className="stack-form">
        <Select label="Frozen input snapshot">
          <option>SNAP-2026-1-008 · validated</option>
        </Select>
        <Select label="Algorithm">
          <option>Joint CP-SAT + adaptive ALNS</option>
          <option>Joint CP-SAT only</option>
          <option>Phased CP-SAT baseline</option>
        </Select>
        <div className="form-grid">
          <label>
            <span>Time budget</span>
            <input value="15 minutes" readOnly />
          </label>
          <label>
            <span>Random seed</span>
            <input value="104729" readOnly />
          </label>
        </div>
        <Select label="Policy profile">
          <option>POL-2026-1.4 · Balanced quality</option>
        </Select>
        <label className="check-row">
          <input type="checkbox" defaultChecked />
          <span>
            <strong>Use previous schedule as solution hint</strong>
            <small>Warm-start from Approved v7</small>
          </span>
        </label>
        <label className="check-row">
          <input type="checkbox" />
          <span>
            <strong>Allow partial diagnostic schedule</strong>
            <small>Cannot be published without approved exception</small>
          </span>
        </label>
      </div>
      <Button disabled={running} onClick={onStart} icon={<Play size={16} />}>
        {running ? "Simulation running…" : "Queue simulated generation"}
      </Button>
    </Card>
  );
}
