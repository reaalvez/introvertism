import { ShieldCheck } from "lucide-react";
import { Card } from "@/components/ui/Card";

type ExperimentControlsCardProps = {
  datasetLabel: string;
  repetitions: number;
  timeBudget: number;
  baseSeed: number;
  onRepetitionsChange: (value: number) => void;
  onTimeBudgetChange: (value: number) => void;
  onBaseSeedChange: (value: number) => void;
};

export function ExperimentControlsCard({
  datasetLabel,
  repetitions,
  timeBudget,
  baseSeed,
  onRepetitionsChange,
  onTimeBudgetChange,
  onBaseSeedChange,
}: ExperimentControlsCardProps) {
  return (
    <Card>
      <h2>Experiment controls</h2>
      <div className="form-grid">
        <label>
          <span>Dataset</span>
          <input value={datasetLabel} readOnly />
        </label>
        <label>
          <span>Paired repetitions</span>
          <input
            type="number"
            min={1}
            max={10}
            value={repetitions}
            onChange={(e) => onRepetitionsChange(Number(e.target.value) || 3)}
          />
        </label>
        <label>
          <span>Time budget (seconds)</span>
          <input
            type="number"
            min={10}
            max={900}
            value={timeBudget}
            onChange={(e) => onTimeBudgetChange(Number(e.target.value) || 300)}
          />
        </label>
        <label>
          <span>Starting seed</span>
          <input
            type="number"
            value={baseSeed}
            onChange={(e) => onBaseSeedChange(Number(e.target.value) || 104729)}
          />
        </label>
      </div>
      <div className="inline-note">
        <ShieldCheck size={17} />
        <span>
          <strong>Matched comparison</strong>
          <small>
            Same frozen instance, objective weights, policy hash, and paired
            seeds.
          </small>
        </span>
      </div>
    </Card>
  );
}
