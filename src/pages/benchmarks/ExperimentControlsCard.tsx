import { ShieldCheck } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/Select";

export function ExperimentControlsCard() {
  return (
    <Card>
      <h2>Experiment controls</h2>
      <div className="form-grid">
        <Select label="Dataset">
          <option>Campus Pilot S1</option>
        </Select>
        <label>
          <span>Repetitions</span>
          <input value="30" readOnly />
        </label>
        <label>
          <span>Time budget</span>
          <input value="300 seconds" readOnly />
        </label>
        <label>
          <span>Seed sequence</span>
          <input value="104729 + run index" readOnly />
        </label>
      </div>
      <div className="inline-note">
        <ShieldCheck size={17} />
        <span>
          <strong>Matched comparison</strong>
          <small>
            Same instance, objective definitions, policy, hardware, and stopping
            rules.
          </small>
        </span>
      </div>
    </Card>
  );
}
